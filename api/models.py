"""Persistent sensor and observation models."""
from __future__ import annotations

from sqlalchemy import Boolean, Float, ForeignKey, Index, Integer, String, UniqueConstraint, true
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Sensor(Base):
    __tablename__ = "sensors"

    sensor_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    display_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    site_type: Mapped[str] = mapped_column(String(16), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=true())
    created_at: Mapped[str] = mapped_column(String(40), nullable=False)
    readings: Mapped[list["SensorReading"]] = relationship(
        back_populates="sensor",
        passive_deletes=True,
    )


class SensorReading(Base):
    __tablename__ = "sensor_readings"
    __table_args__ = (
        UniqueConstraint("sensor_id", "observed_at", name="uq_sensor_reading_timestamp"),
        Index("ix_sensor_readings_sensor_timestamp", "sensor_id", "observed_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sensor_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("sensors.sensor_id", ondelete="RESTRICT"),
        nullable=False,
    )
    observed_at: Mapped[str] = mapped_column(String(40), nullable=False)
    air_temp_c: Mapped[float] = mapped_column(Float, nullable=False)
    relative_humidity_pct: Mapped[float] = mapped_column(Float, nullable=False)
    surface_temp_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    wind_speed_m_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    heat_index_c: Mapped[float] = mapped_column(Float, nullable=False)
    heat_risk: Mapped[str] = mapped_column(String(24), nullable=False)
    created_at: Mapped[str] = mapped_column(String(40), nullable=False)

    sensor: Mapped[Sensor] = relationship(back_populates="readings")
