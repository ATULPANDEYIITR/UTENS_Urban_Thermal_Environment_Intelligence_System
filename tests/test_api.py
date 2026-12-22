from __future__ import annotations

import asyncio
import os
import tempfile
import unittest

import httpx
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.orm import Session

from api.config import Settings
from api.database import build_engine
from api.main import create_app
from api.models import Base, Sensor, SensorReading

API_KEY = "utens-test-api-key-value-at-least-32-characters"




class SyncASGIClient:
    """Synchronous test adapter using HTTPX's supported ASGI transport."""

    def __init__(self, app):
        self.app = app

    def request(self, method, url, **kwargs):
        async def send():
            transport = httpx.ASGITransport(app=self.app)
            async with httpx.AsyncClient(
                transport=transport,
                base_url="http://testserver",
            ) as client:
                return await client.request(method, url, **kwargs)
        return asyncio.run(send())

    def get(self, url, **kwargs):
        return self.request("GET", url, **kwargs)

    def post(self, url, **kwargs):
        return self.request("POST", url, **kwargs)

    def patch(self, url, **kwargs):
        return self.request("PATCH", url, **kwargs)


class SensorApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary_directory = tempfile.TemporaryDirectory()
        configured_url = os.getenv("UTENS_TEST_DATABASE_URL")
        if configured_url:
            cls.database_url = configured_url
        else:
            db_path = Path(cls.temporary_directory.name) / "utens_api_tests.db"
            cls.database_url = f"sqlite:///{db_path.as_posix()}"
        cls.engine = build_engine(cls.database_url)
        Base.metadata.create_all(cls.engine)

    @classmethod
    def tearDownClass(cls):
        cls.engine.dispose()
        cls.temporary_directory.cleanup()

    def setUp(self):
        with Session(self.engine) as session:
            session.execute(delete(SensorReading))
            session.execute(delete(Sensor))
            session.commit()
        self.app = create_app(Settings(
            database_url=self.database_url,
            api_key=API_KEY,
            max_page_size=50,
            max_body_bytes=65536,
        ))
        self.client = SyncASGIClient(self.app)
        self.headers = {"X-API-Key": API_KEY}

    def tearDown(self):
        self.app.state.engine.dispose()

    def register_sensor(self, sensor_id="station-01"):
        return self.client.post(
            "/api/v1/sensors",
            headers=self.headers,
            json={
                "sensor_id": sensor_id,
                "display_name": "Roof station",
                "site_type": "urban",
                "latitude": 26.85,
                "longitude": 80.95,
            },
        )

    def register_sensor_at(self, sensor_id, latitude, longitude, site_type="urban"):
        return self.client.post(
            "/api/v1/sensors",
            headers=self.headers,
            json={
                "sensor_id": sensor_id,
                "display_name": sensor_id,
                "site_type": site_type,
                "latitude": latitude,
                "longitude": longitude,
            },
        )

    def add_reading_for(
        self,
        sensor_id,
        timestamp="2026-06-01T14:00:00+05:30",
        air_temp_c=38.0,
        humidity_pct=60.0,
    ):
        return self.client.post(
            "/api/v1/readings",
            headers=self.headers,
            json={
                "sensor_id": sensor_id,
                "observed_at": timestamp,
                "air_temp_c": air_temp_c,
                "relative_humidity_pct": humidity_pct,
            },
        )

    def add_reading(self, timestamp="2026-06-01T14:00:00+05:30", **overrides):
        payload = {
            "sensor_id": "station-01",
            "observed_at": timestamp,
            "air_temp_c": 38.0,
            "relative_humidity_pct": 60.0,
            "surface_temp_c": 54.0,
            "wind_speed_m_s": 1.5,
        }
        payload.update(overrides)
        return self.client.post("/api/v1/readings", headers=self.headers, json=payload)

    def bulk_reading(self, timestamp, sensor_id="station-01", air_temp_c=38.0):
        return {
            "sensor_id": sensor_id,
            "observed_at": timestamp,
            "air_temp_c": air_temp_c,
            "relative_humidity_pct": 60.0,
            "surface_temp_c": 54.0,
            "wind_speed_m_s": 1.5,
        }

    def post_bulk(self, readings):
        return self.client.post(
            "/api/v1/readings/bulk",
            headers=self.headers,
            json={"readings": readings},
        )

    def test_health_endpoint_does_not_require_api_key(self):
        response = self.client.get("/healthz")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    def test_openapi_reports_current_application_version(self):
        response = self.client.get("/openapi.json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["info"]["version"], "2.1.0")

    def test_heatmap_interpolates_recent_active_sensor_observations(self):
        sensors = [
            ("heat-a", 26.850, 80.950, 37.0),
            ("heat-b", 26.860, 80.965, 40.0),
            ("heat-c", 26.840, 80.940, 35.0),
        ]
        for sensor_id, latitude, longitude, _ in sensors:
            self.assertEqual(self.register_sensor_at(sensor_id, latitude, longitude).status_code, 201)
        for sensor_id, _, _, air_temp in sensors:
            self.assertEqual(
                self.add_reading_for(sensor_id, air_temp_c=air_temp).status_code,
                201,
            )
        response = self.client.get(
            "/api/v1/heatmap",
            headers=self.headers,
            params={
                "at": "2026-06-01T14:30:00+05:30",
                "window_minutes": 60,
                "resolution": 4,
                "power": 2.0,
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["source_count"], 3)
        self.assertEqual(len(body["surface"]["grid_heat_index_c"]), 4)
        self.assertTrue(all(len(row) == 4 for row in body["surface"]["grid_heat_index_c"]))
        self.assertGreaterEqual(body["surface"]["min_heat_index_c"], 35.0)
        self.assertLessEqual(body["surface"]["max_heat_index_c"], 65.0)
        self.assertIn("not measurements", body["surface"]["limitation"])

    def test_heatmap_requires_three_recent_sensor_observations(self):
        sensors = [
            ("heat-a", 26.850, 80.950),
            ("heat-b", 26.860, 80.965),
            ("heat-c", 26.840, 80.940),
        ]
        for sensor_id, latitude, longitude in sensors:
            self.register_sensor_at(sensor_id, latitude, longitude)
        self.add_reading_for("heat-a")
        self.add_reading_for("heat-b")
        self.add_reading_for(
            "heat-c",
            timestamp="2026-06-01T10:00:00Z",
        )
        response = self.client.get(
            "/api/v1/heatmap",
            headers=self.headers,
            params={"at": "2026-06-01T14:30:00+05:30", "window_minutes": 30},
        )
        self.assertEqual(response.status_code, 422)
        self.assertIn("three active sensors", response.json()["detail"])

    def test_heatmap_ignores_inactive_sensor(self):
        sensors = [
            ("heat-a", 26.850, 80.950),
            ("heat-b", 26.860, 80.965),
            ("heat-c", 26.840, 80.940),
        ]
        for sensor_id, latitude, longitude in sensors:
            self.register_sensor_at(sensor_id, latitude, longitude)
            self.add_reading_for(sensor_id)
        self.client.patch(
            "/api/v1/sensors/heat-c",
            headers=self.headers,
            json={"is_active": False},
        )
        response = self.client.get(
            "/api/v1/heatmap",
            headers=self.headers,
            params={"at": "2026-06-01T14:30:00+05:30"},
        )
        self.assertEqual(response.status_code, 422)

    def test_heatmap_requires_timezone_aware_as_of_time(self):
        response = self.client.get(
            "/api/v1/heatmap",
            headers=self.headers,
            params={"at": "2026-06-01T14:30:00"},
        )
        self.assertEqual(response.status_code, 422)

    def test_heatmap_rejects_future_as_of_time(self):
        response = self.client.get(
            "/api/v1/heatmap",
            headers=self.headers,
            params={"at": "2035-06-01T14:30:00Z"},
        )
        self.assertEqual(response.status_code, 422)

    def test_dashboard_and_static_assets_are_served_without_api_key(self):
        page = self.client.get("/dashboard")
        script = self.client.get("/static/dashboard.js")
        stylesheet = self.client.get("/static/dashboard.css")
        self.assertEqual(page.status_code, 200)
        self.assertIn("UTENS", page.text)
        self.assertIn("Operations", page.text)
        self.assertIn("/static/dashboard.js", page.text)
        self.assertEqual(script.status_code, 200)
        self.assertNotIn("localStorage", script.text)
        self.assertEqual(stylesheet.status_code, 200)

    def test_readiness_endpoint_checks_database(self):
        response = self.client.get("/readyz")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["database"], "connected")

    def test_sensor_registration_persists_sensor(self):
        response = self.register_sensor()
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["sensor_id"], "station-01")
        listing = self.client.get("/api/v1/sensors", headers=self.headers)
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.json()["total"], 1)

    def test_duplicate_sensor_id_conflicts(self):
        self.assertEqual(self.register_sensor().status_code, 201)
        self.assertEqual(self.register_sensor().status_code, 409)

    def test_sensor_id_rejects_unsafe_characters(self):
        self.assertEqual(self.register_sensor("../secret").status_code, 422)

    def test_sensor_coordinates_are_validated(self):
        response = self.client.post(
            "/api/v1/sensors",
            headers=self.headers,
            json={
                "sensor_id": "bad-coord",
                "site_type": "urban",
                "latitude": 91,
                "longitude": 0,
            },
        )
        self.assertEqual(response.status_code, 422)

    def test_sensor_can_be_deactivated_and_reactivated(self):
        self.register_sensor()
        deactivated = self.client.patch(
            "/api/v1/sensors/station-01",
            headers=self.headers,
            json={"is_active": False},
        )
        self.assertEqual(deactivated.status_code, 200)
        self.assertFalse(deactivated.json()["is_active"])
        self.assertEqual(self.add_reading().status_code, 409)
        reactivated = self.client.patch(
            "/api/v1/sensors/station-01",
            headers=self.headers,
            json={"is_active": True},
        )
        self.assertTrue(reactivated.json()["is_active"])

    def test_reading_ingestion_calculates_heat_index_and_normalizes_utc(self):
        self.register_sensor()
        response = self.add_reading()
        self.assertEqual(response.status_code, 201, response.text)
        body = response.json()
        self.assertTrue(body["observed_at"].startswith("2026-06-01T08:30:00."))
        self.assertTrue(body["observed_at"].endswith("Z"))
        self.assertGreater(body["heat_index_c"], 38)
        self.assertTrue(body["heat_risk"])

    def test_reading_requires_registered_sensor(self):
        self.assertEqual(self.add_reading().status_code, 404)

    def test_duplicate_sensor_timestamp_conflicts(self):
        self.register_sensor()
        self.assertEqual(self.add_reading().status_code, 201)
        self.assertEqual(self.add_reading().status_code, 409)

    def test_reading_validation_rejects_bad_measurements(self):
        self.register_sensor()
        self.assertEqual(self.add_reading(relative_humidity_pct=101).status_code, 422)

    def test_reading_requires_timezone_aware_timestamp(self):
        self.register_sensor()
        self.assertEqual(
            self.add_reading(timestamp="2026-06-01T14:00:00").status_code,
            422,
        )

    def test_reading_query_filters_and_paginates(self):
        self.register_sensor()
        self.add_reading()
        self.add_reading(timestamp="2026-06-01T15:00:00Z", air_temp_c=39)
        response = self.client.get(
            "/api/v1/readings",
            headers=self.headers,
            params={"sensor_id": "station-01", "limit": 1},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total"], 2)
        self.assertEqual(len(response.json()["items"]), 1)
        self.assertEqual(response.json()["items"][0]["air_temp_c"], 39.0)

    def test_since_after_until_is_rejected(self):
        self.register_sensor()
        response = self.client.get(
            "/api/v1/readings",
            headers=self.headers,
            params={
                "since": "2026-06-02T00:00:00Z",
                "until": "2026-06-01T00:00:00Z",
            },
        )
        self.assertEqual(response.status_code, 422)

    def test_api_key_is_required(self):
        self.assertEqual(self.client.get("/api/v1/sensors").status_code, 401)

    def test_incorrect_api_key_is_rejected(self):
        response = self.client.get("/api/v1/sensors", headers={"X-API-Key": "wrong"})
        self.assertEqual(response.status_code, 401)

    def test_bulk_ingestion_accepts_multiple_readings_atomically(self):
        self.register_sensor()
        response = self.post_bulk([
            self.bulk_reading("2026-06-01T14:00:00+05:30", air_temp_c=38),
            self.bulk_reading("2026-06-01T15:00:00+05:30", air_temp_c=39),
        ])
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["accepted_count"], 2)
        self.assertEqual(len(response.json()["items"]), 2)
        listing = self.client.get("/api/v1/readings", headers=self.headers)
        self.assertEqual(listing.json()["total"], 2)

    def test_bulk_rejects_utc_equivalent_duplicate_timestamps(self):
        self.register_sensor()
        response = self.post_bulk([
            self.bulk_reading("2026-06-01T14:00:00+05:30"),
            self.bulk_reading("2026-06-01T08:30:00Z"),
        ])
        self.assertEqual(response.status_code, 409)
        listing = self.client.get("/api/v1/readings", headers=self.headers)
        self.assertEqual(listing.json()["total"], 0)

    def test_bulk_rejects_unregistered_sensor_without_partial_write(self):
        self.register_sensor()
        response = self.post_bulk([
            self.bulk_reading("2026-06-01T14:00:00Z"),
            self.bulk_reading("2026-06-01T14:00:00Z", sensor_id="unknown-station"),
        ])
        self.assertEqual(response.status_code, 404)
        listing = self.client.get("/api/v1/readings", headers=self.headers)
        self.assertEqual(listing.json()["total"], 0)

    def test_bulk_rejects_inactive_sensor(self):
        self.register_sensor()
        self.client.patch(
            "/api/v1/sensors/station-01",
            headers=self.headers,
            json={"is_active": False},
        )
        response = self.post_bulk([self.bulk_reading("2026-06-01T14:00:00Z")])
        self.assertEqual(response.status_code, 409)

    def test_bulk_database_conflict_rolls_back_entire_batch(self):
        self.register_sensor()
        self.add_reading(timestamp="2026-06-01T14:00:00+05:30")
        response = self.post_bulk([
            self.bulk_reading("2026-06-01T15:00:00+05:30"),
            self.bulk_reading("2026-06-01T08:30:00Z"),
        ])
        self.assertEqual(response.status_code, 409)
        listing = self.client.get("/api/v1/readings", headers=self.headers)
        self.assertEqual(listing.json()["total"], 1)

    def test_bulk_limit_rejects_more_than_100_readings(self):
        response = self.post_bulk([
            self.bulk_reading(f"2026-06-01T{hour:02d}:{minute:02d}:00Z")
            for hour in range(2)
            for minute in range(51)
        ])
        self.assertEqual(response.status_code, 422)

    def test_missing_api_key_configuration_fails_closed(self):
        app = create_app(Settings(
            database_url=self.database_url,
            api_key=None,
            max_page_size=50,
            max_body_bytes=65536,
        ))
        try:
            response = SyncASGIClient(app).get("/api/v1/sensors")
            self.assertEqual(response.status_code, 503)
        finally:
            app.state.engine.dispose()

    def test_readiness_fails_when_schema_has_not_been_migrated(self):
        with tempfile.TemporaryDirectory() as folder:
            db_path = Path(folder) / "unmigrated.db"
            app = create_app(Settings(
                database_url=f"sqlite:///{db_path.as_posix()}",
                api_key=API_KEY,
                max_page_size=50,
                max_body_bytes=65536,
            ))
            try:
                response = SyncASGIClient(app).get("/readyz")
                self.assertEqual(response.status_code, 503)
            finally:
                app.state.engine.dispose()

    def test_oversized_request_is_rejected_before_json_validation(self):
        app = create_app(Settings(
            database_url=self.database_url,
            api_key=API_KEY,
            max_page_size=50,
            max_body_bytes=1024,
        ))
        payload = {
            "sensor_id": "large-payload",
            "display_name": "x" * 2000,
            "site_type": "urban",
            "latitude": 26.85,
            "longitude": 80.95,
        }
        try:
            response = SyncASGIClient(app).post(
                "/api/v1/sensors",
                headers={"X-API-Key": API_KEY},
                json=payload,
            )
            self.assertEqual(response.status_code, 413)
        finally:
            app.state.engine.dispose()


if __name__ == "__main__":
    unittest.main()
