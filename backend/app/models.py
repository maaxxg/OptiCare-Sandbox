"""Request/response models for POST /solve. See the task brief for the contract.
Field names are snake_case, times are minutes since midnight, distances are metres."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app import config

Mobility = Literal["walks", "cane", "wheelchair", "stretcher"]
DepartmentKey = Literal["interna", "kirurgija", "neurologija", "radiologija", "fizikalna", "dijaliza"]
TimeWindow = Literal["any", "morning", "afternoon"]
Lat = Field(ge=config.LAT_MIN, le=config.LAT_MAX)
Lon = Field(ge=config.LON_MIN, le=config.LON_MAX)


class _Strict(BaseModel):
    # Unknown fields are rejected, so no personal data can slip in.
    model_config = ConfigDict(extra="forbid")


class Point(_Strict):
    lat: float = Lat
    lon: float = Lon


class HospitalIn(Point):
    open_hour: int = Field(default=config.DEFAULT_OPEN_HOUR, ge=6, le=11)
    close_hour: int = Field(default=config.DEFAULT_CLOSE_HOUR, ge=13, le=20)
    slots_per_hour: int = Field(default=config.DEFAULT_SLOTS_PER_HOUR, ge=1, le=20)


class PatientIn(_Strict):
    id: int = Field(ge=1)
    lat: float = Lat
    lon: float = Lon
    mobility: Mobility
    department: DepartmentKey = config.DEFAULT_DEPARTMENT
    time_window: TimeWindow = "any"
    lives_alone: bool = False
    day: int = Field(default=0, ge=0)  # ignored in S2
    own_car: bool = False
    takes_others: bool = False
    offered_seats: int = Field(default=0, ge=0, le=4)

    @model_validator(mode="after")
    def _validate_own_car(self):
        if self.takes_others:
            if not self.own_car:
                raise ValueError("takes_others requires own_car")
            if self.mobility not in ("walks", "cane"):
                raise ValueError("takes_others requires mobility walks or cane")
            if not (1 <= self.offered_seats <= 4):
                raise ValueError("offered_seats must be 1..4 when takes_others is true")
        elif self.offered_seats != 0:
            raise ValueError("offered_seats must be 0 when takes_others is false")
        return self


class VehicleIn(_Strict):
    type: str

    @field_validator("type")
    @classmethod
    def _validate_type(cls, v: str) -> str:
        if v not in config.VEHICLE_TYPE:
            raise ValueError(f"unknown vehicle type: {v}")
        return v


class SolveRequest(_Strict):
    hospital: HospitalIn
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
    "no_wheelchair_vehicle",
    "no_stretcher_vehicle",
    "not_reachable",
    "no_capacity",
    "no_road",
    "no_time_slot",
    "no_slot",
]


class Stop(BaseModel):
    kind: StopKind
    patient_id: int | None
    lat: float
    lon: float
    time: int
    depart_time: int | None = None  # when the vehicle leaves this stop; None for the last stop
    road_point: tuple[float, float] | None = None


class Route(BaseModel):
    vehicle: int
    driver_patient_id: int | None = None
    stops: list[Stop]
    distance_m: int = 0
    geometry: list[tuple[float, float]] | None = None


class Served(BaseModel):
    patient_id: int
    vehicle: int
    pickup_time: int
    arrival_time: int


class Unserved(BaseModel):
    patient_id: int
    reason: UnservedReason


class Summary(BaseModel):
    served: int
    total: int
    distance_m: int  # hospital vehicles only
    trips: int
    trips_one_per_patient: int


class SolveResponse(BaseModel):
    travel_time_source: Literal["straight_line", "road"]
    routes: list[Route]
    served: list[Served]
    unserved: list[Unserved]
    summary: Summary
