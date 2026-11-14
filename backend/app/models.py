"""Request/response models for POST /solve. See the task brief for the contract.
Field names are snake_case, times are minutes since midnight, distances are metres."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app import config

Mobility = Literal["walks", "cane", "wheelchair", "stretcher"]
Lat = Field(ge=config.LAT_MIN, le=config.LAT_MAX)
Lon = Field(ge=config.LON_MIN, le=config.LON_MAX)


class _Strict(BaseModel):
    # Unknown fields are rejected, so no personal data can slip in.
    model_config = ConfigDict(extra="forbid")


class Point(_Strict):
    lat: float = Lat
    lon: float = Lon


class PatientIn(_Strict):
    id: int = Field(ge=1)
    lat: float = Lat
    lon: float = Lon
    mobility: Mobility
    day: int = Field(default=0, ge=0)  # ignored in S2


class VehicleIn(_Strict):
    type: str

    @field_validator("type")
    @classmethod
    def _validate_type(cls, v: str) -> str:
        if v not in config.VEHICLE_TYPE:
            raise ValueError(f"unknown vehicle type: {v}")
        return v


class SolveRequest(_Strict):
    hospital: Point
    vehicles: list[VehicleIn] = Field(min_length=1, max_length=config.MAX_VEHICLES)
    patients: list[PatientIn] = Field(min_length=1, max_length=config.MAX_PATIENTS)

    @model_validator(mode="after")
    def _unique_ids(self):
        ids = [p.id for p in self.patients]
        if len(ids) != len(set(ids)):
            raise ValueError("patient ids must be unique")
        return self


StopKind = Literal["start", "pickup", "dropoff", "end"]
UnservedReason = Literal[
    "no_wheelchair_vehicle", "no_stretcher_vehicle", "not_reachable", "no_capacity"
]


class Stop(BaseModel):
    kind: StopKind
    patient_id: int | None
    lat: float
    lon: float
    time: int


class Route(BaseModel):
    vehicle: int
    stops: list[Stop]


class Served(BaseModel):
    patient_id: int
    vehicle: int
    pickup_time: int
    arrival_time: int


class Unserved(BaseModel):
    patient_id: int
    reason: UnservedReason


class SolveResponse(BaseModel):
    travel_time_source: Literal["straight_line", "road"]
    routes: list[Route]
    served: list[Served]
    unserved: list[Unserved]
