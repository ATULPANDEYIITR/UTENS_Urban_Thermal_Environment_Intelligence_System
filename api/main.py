"""Authenticated sensor registry and observation-ingestion API."""
from __future__ import annotations

import hmac
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Security
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.security import APIKeyHeader
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from api.config import Settings
from api.database import build_engine, build_session_factory
from api.models import Sensor, SensorReading
from api.spatial import interpolate_heat_surface
from api.schemas import (
    ReadingBatchCreate,
    ReadingBatchResponse,
    ReadingCreate,
    ReadingPage,
    ReadingResponse,
    SensorCreate,
    SensorPage,
    SensorResponse,
    SensorStatusUpdate,
)
from utens_thermal import heat_index_c, heat_risk

API_KEY_HEADER = APIKeyHeader(name="X-API-Key", auto_error=False)
WEB_ROOT = Path(__file__).resolve().parent.parent / "web"


def utc_now_text() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def utc_datetime_text(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def sensor_response(sensor: Sensor) -> SensorResponse:
    return SensorResponse(
        sensor_id=sensor.sensor_id,
        display_name=sensor.display_name,
        site_type=sensor.site_type,
        latitude=sensor.latitude,
        longitude=sensor.longitude,
        is_active=sensor.is_active,
        created_at=sensor.created_at,
    )


def reading_response(reading: SensorReading) -> ReadingResponse:
    return ReadingResponse(
        id=reading.id,
        sensor_id=reading.sensor_id,
        observed_at=reading.observed_at,
        air_temp_c=reading.air_temp_c,
        relative_humidity_pct=reading.relative_humidity_pct,
        surface_temp_c=reading.surface_temp_c,
        wind_speed_m_s=reading.wind_speed_m_s,
        heat_index_c=reading.heat_index_c,
        heat_risk=reading.heat_risk,
        created_at=reading.created_at,
    )


def get_session(request: Request):
    with request.app.state.session_factory() as session:
        yield session


def require_api_key(
    request: Request,
    supplied_key: str | None = Security(API_KEY_HEADER),
) -> None:
    configured_key = request.app.state.settings.api_key
    if not configured_key or len(configured_key) < 32:
        raise HTTPException(
            status_code=503,
            detail="API authentication is not configured. Set UTENS_API_KEY to a secret of at least 32 characters.",
        )
    if supplied_key is None or not hmac.compare_digest(supplied_key, configured_key):
        raise HTTPException(
            status_code=401,
            detail="A valid X-API-Key header is required.",
            headers={"WWW-Authenticate": "ApiKey"},
        )


def create_app(settings: Settings | None = None) -> FastAPI:
    runtime_settings = settings or Settings.from_env()
    engine = build_engine(runtime_settings.database_url)
    session_factory = build_session_factory(engine)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        engine.dispose()

    app = FastAPI(
        title="UTENS Sensor API",
        description=(
            "Authenticated sensor registration and thermal observation ingestion. "
            "All timestamps are normalized to UTC."
        ),
        version="2.2.0",
        lifespan=lifespan,
    )
    app.state.settings = runtime_settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.mount("/static", StaticFiles(directory=WEB_ROOT), name="static")

    @app.middleware("http")
    async def enforce_body_limit(request: Request, call_next):
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                body_size = int(content_length)
            except ValueError:
                body_size = 0
            if body_size < 0 or body_size > runtime_settings.max_body_bytes:
                return JSONResponse(
                    status_code=413,
                    content={"detail": "Request body exceeds the configured size limit."},
                )
        return await call_next(request)

    @app.get("/dashboard", include_in_schema=False)
    def dashboard() -> FileResponse:
        return FileResponse(WEB_ROOT / "index.html", media_type="text/html")

    @app.get("/healthz", tags=["system"])
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "utens-api"}

    @app.get("/readyz", tags=["system"])
    def readiness(session: Session = Depends(get_session)) -> dict[str, str]:
        try:
            session.execute(select(Sensor.sensor_id).limit(1))
        except SQLAlchemyError as exc:
            raise HTTPException(status_code=503, detail="Database is not ready.") from exc
        return {"status": "ready", "database": "connected"}

    @app.post(
        "/api/v1/sensors",
        response_model=SensorResponse,
        status_code=201,
        tags=["sensors"],
        dependencies=[Depends(require_api_key)],
    )
    def register_sensor(payload: SensorCreate, session: Session = Depends(get_session)):
        if session.get(Sensor, payload.sensor_id) is not None:
            raise HTTPException(status_code=409, detail="Sensor ID is already registered.")
        sensor = Sensor(
            sensor_id=payload.sensor_id,
            display_name=payload.display_name or None,
            site_type=payload.site_type,
            latitude=payload.latitude,
            longitude=payload.longitude,
            is_active=True,
            created_at=utc_now_text(),
        )
        session.add(sensor)
        try:
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            raise HTTPException(status_code=409, detail="Sensor ID is already registered.") from exc
        session.refresh(sensor)
        return sensor_response(sensor)

    @app.get(
        "/api/v1/sensors",
        response_model=SensorPage,
        tags=["sensors"],
        dependencies=[Depends(require_api_key)],
    )
    def list_sensors(
        limit: int = Query(default=100, ge=1, le=runtime_settings.max_page_size),
        offset: int = Query(default=0, ge=0),
        session: Session = Depends(get_session),
    ):
        total = session.scalar(select(func.count()).select_from(Sensor)) or 0
        sensors = session.scalars(
            select(Sensor).order_by(Sensor.sensor_id).offset(offset).limit(limit)
        ).all()
        return SensorPage(total=total, items=[sensor_response(item) for item in sensors])

    @app.patch(
        "/api/v1/sensors/{sensor_id}",
        response_model=SensorResponse,
        tags=["sensors"],
        dependencies=[Depends(require_api_key)],
    )
    def set_sensor_status(
        sensor_id: str,
        payload: SensorStatusUpdate,
        session: Session = Depends(get_session),
    ):
        sensor = session.get(Sensor, sensor_id)
        if sensor is None:
            raise HTTPException(status_code=404, detail="Sensor was not found.")
        sensor.is_active = payload.is_active
        session.commit()
        session.refresh(sensor)
        return sensor_response(sensor)

    @app.post(
        "/api/v1/readings",
        response_model=ReadingResponse,
        status_code=201,
        tags=["readings"],
        dependencies=[Depends(require_api_key)],
    )
    def ingest_reading(payload: ReadingCreate, session: Session = Depends(get_session)):
        sensor = session.get(Sensor, payload.sensor_id)
        if sensor is None:
            raise HTTPException(status_code=404, detail="Sensor is not registered.")
        if not sensor.is_active:
            raise HTTPException(status_code=409, detail="Sensor is inactive.")
        observed_at = utc_datetime_text(payload.observed_at)
        index = heat_index_c(payload.air_temp_c, payload.relative_humidity_pct)
        reading = SensorReading(
            sensor_id=payload.sensor_id,
            observed_at=observed_at,
            air_temp_c=payload.air_temp_c,
            relative_humidity_pct=payload.relative_humidity_pct,
            surface_temp_c=payload.surface_temp_c,
            wind_speed_m_s=payload.wind_speed_m_s,
            heat_index_c=index,
            heat_risk=heat_risk(index),
            created_at=utc_now_text(),
        )
        session.add(reading)
        try:
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            raise HTTPException(
                status_code=409,
                detail="A reading for this sensor and timestamp already exists.",
            ) from exc
        session.refresh(reading)
        return reading_response(reading)

    @app.post(
        "/api/v1/readings/bulk",
        response_model=ReadingBatchResponse,
        status_code=201,
        tags=["readings"],
        dependencies=[Depends(require_api_key)],
    )
    def ingest_readings_bulk(
        payload: ReadingBatchCreate,
        session: Session = Depends(get_session),
    ):
        sensor_ids = {item.sensor_id for item in payload.readings}
        sensors = session.scalars(
            select(Sensor).where(Sensor.sensor_id.in_(sensor_ids))
        ).all()
        sensors_by_id = {sensor.sensor_id: sensor for sensor in sensors}
        missing = sorted(sensor_ids - sensors_by_id.keys())
        if missing:
            raise HTTPException(
                status_code=404,
                detail="Unregistered sensors in batch: " + ", ".join(missing),
            )
        inactive = sorted(
            sensor_id for sensor_id in sensor_ids if not sensors_by_id[sensor_id].is_active
        )
        if inactive:
            raise HTTPException(
                status_code=409,
                detail="Inactive sensors in batch: " + ", ".join(inactive),
            )

        seen: set[tuple[str, str]] = set()
        new_readings: list[SensorReading] = []
        for item in payload.readings:
            observed_at = utc_datetime_text(item.observed_at)
            key = (item.sensor_id, observed_at)
            if key in seen:
                raise HTTPException(
                    status_code=409,
                    detail="The batch contains duplicate sensor/timestamp readings.",
                )
            seen.add(key)
            index = heat_index_c(item.air_temp_c, item.relative_humidity_pct)
            new_readings.append(
                SensorReading(
                    sensor_id=item.sensor_id,
                    observed_at=observed_at,
                    air_temp_c=item.air_temp_c,
                    relative_humidity_pct=item.relative_humidity_pct,
                    surface_temp_c=item.surface_temp_c,
                    wind_speed_m_s=item.wind_speed_m_s,
                    heat_index_c=index,
                    heat_risk=heat_risk(index),
                    created_at=utc_now_text(),
                )
            )

        session.add_all(new_readings)
        try:
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            raise HTTPException(
                status_code=409,
                detail="At least one batch reading conflicts with an existing observation.",
            ) from exc
        for reading in new_readings:
            session.refresh(reading)
        return ReadingBatchResponse(
            accepted_count=len(new_readings),
            items=[reading_response(item) for item in new_readings],
        )

    @app.get(
        "/api/v1/heatmap",
        tags=["spatial"],
        dependencies=[Depends(require_api_key)],
    )
    def get_heat_surface(
        at: datetime,
        window_minutes: int = Query(default=60, ge=1, le=1440),
        resolution: int = Query(default=16, ge=4, le=40),
        power: float = Query(default=2.0, ge=1.0, le=4.0),
        session: Session = Depends(get_session),
    ):
        if at.tzinfo is None or at.utcoffset() is None:
            raise HTTPException(
                status_code=422,
                detail="at must include a timezone offset.",
            )
        at_utc = at.astimezone(timezone.utc)
        if at_utc > datetime.now(timezone.utc) + timedelta(minutes=5):
            raise HTTPException(
                status_code=422,
                detail="at must not be more than five minutes in the future.",
            )
        window_start = at_utc - timedelta(minutes=window_minutes)
        rows = session.execute(
            select(
                SensorReading,
                Sensor.latitude,
                Sensor.longitude,
                Sensor.site_type,
            )
            .join(Sensor, Sensor.sensor_id == SensorReading.sensor_id)
            .where(
                Sensor.is_active.is_(True),
                SensorReading.observed_at >= utc_datetime_text(window_start),
                SensorReading.observed_at <= utc_datetime_text(at_utc),
            )
            .order_by(SensorReading.observed_at.desc(), SensorReading.id.desc())
        ).all()

        seen_sensor_ids: set[str] = set()
        samples: list[dict[str, float | str]] = []
        source_observations: list[dict[str, object]] = []
        for reading, latitude, longitude, site_type in rows:
            if reading.sensor_id in seen_sensor_ids:
                continue
            seen_sensor_ids.add(reading.sensor_id)
            samples.append({
                "sensor_id": reading.sensor_id,
                "latitude": float(latitude),
                "longitude": float(longitude),
                "heat_index_c": float(reading.heat_index_c),
            })
            source_observations.append({
                "sensor_id": reading.sensor_id,
                "site_type": site_type,
                "observed_at": reading.observed_at,
                "latitude": float(latitude),
                "longitude": float(longitude),
                "heat_index_c": float(reading.heat_index_c),
            })

        if len(samples) < 3:
            raise HTTPException(
                status_code=422,
                detail=(
                    "At least three active sensors need observations inside the requested "
                    "time window to create a spatial heat surface."
                ),
            )
        try:
            surface = interpolate_heat_surface(
                samples,
                resolution=resolution,
                power=power,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {
            "at": utc_datetime_text(at_utc),
            "window_minutes": window_minutes,
            "source_count": len(samples),
            "sources": source_observations,
            "surface": surface,
        }

    @app.get(
        "/api/v1/readings",
        response_model=ReadingPage,
        tags=["readings"],
        dependencies=[Depends(require_api_key)],
    )
    def list_readings(
        sensor_id: str | None = Query(default=None, min_length=1, max_length=64),
        since: datetime | None = None,
        until: datetime | None = None,
        limit: int = Query(default=100, ge=1, le=runtime_settings.max_page_size),
        offset: int = Query(default=0, ge=0),
        session: Session = Depends(get_session),
    ):
        if since is not None and (since.tzinfo is None or since.utcoffset() is None):
            raise HTTPException(status_code=422, detail="since must include a timezone offset.")
        if until is not None and (until.tzinfo is None or until.utcoffset() is None):
            raise HTTPException(status_code=422, detail="until must include a timezone offset.")
        if since is not None and until is not None and since > until:
            raise HTTPException(status_code=422, detail="since must not be later than until.")
        filters = []
        if sensor_id is not None:
            filters.append(SensorReading.sensor_id == sensor_id)
        if since is not None:
            filters.append(SensorReading.observed_at >= utc_datetime_text(since))
        if until is not None:
            filters.append(SensorReading.observed_at <= utc_datetime_text(until))
        total = session.scalar(
            select(func.count()).select_from(SensorReading).where(*filters)
        ) or 0
        query = (
            select(SensorReading)
            .where(*filters)
            .order_by(SensorReading.observed_at.desc(), SensorReading.id.desc())
            .offset(offset)
            .limit(limit)
        )
        readings = session.scalars(query).all()
        return ReadingPage(total=total, items=[reading_response(item) for item in readings])

    return app


app = create_app()
