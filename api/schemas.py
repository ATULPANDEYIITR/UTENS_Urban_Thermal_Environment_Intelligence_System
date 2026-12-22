"""Request and response validation for the UTENS REST API."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)

SensorId = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=64,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]*$",
    ),
]
SiteType = Literal["urban", "suburban", "rural", "reference"]


class InputModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        allow_inf_nan=False,
    )


class SensorCreate(InputModel):
    sensor_id: SensorId
    display_name: str | None = Field(default=None, max_length=120)
    site_type: SiteType
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class SensorStatusUpdate(InputModel):
    is_active: bool


class SensorResponse(BaseModel):
    sensor_id: str
    display_name: str | None
    site_type: str
    latitude: float
    longitude: float
    is_active: bool
    created_at: str


class ReadingCreate(InputModel):
    sensor_id: SensorId
    observed_at: AwareDatetime
    air_temp_c: float = Field(ge=-80, le=80)
    relative_humidity_pct: float = Field(ge=0, le=100)
    surface_temp_c: float | None = Field(default=None, ge=-80, le=120)
    wind_speed_m_s: float | None = Field(default=None, ge=0, le=100)

    @field_validator("observed_at")
    @classmethod
    def normalize_observed_at(cls, value: datetime) -> datetime:
        return value.astimezone(timezone.utc)


class ReadingResponse(BaseModel):
    id: int
    sensor_id: str
    observed_at: str
    air_temp_c: float
    relative_humidity_pct: float
    surface_temp_c: float | None
    wind_speed_m_s: float | None
    heat_index_c: float
    heat_risk: str
    created_at: str


class ReadingBatchCreate(InputModel):
    readings: list[ReadingCreate] = Field(min_length=1, max_length=100)


class ReadingBatchResponse(BaseModel):
    accepted_count: int
    items: list[ReadingResponse]


class SensorPage(BaseModel):
    total: int
    items: list[SensorResponse]


class ReadingPage(BaseModel):
    total: int
    items: list[ReadingResponse]
