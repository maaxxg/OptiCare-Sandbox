"""Internal plan representation: times in seconds since midnight. The solver produces it,
the verifier checks it, the planner converts it to the API response."""

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class PlanStop:
    kind: Literal["start", "pickup", "dropoff", "end"]
    patient_id: int | None
    time_s: int


@dataclass
class PlanRoute:
    vehicle: int  # 1-based
    stops: list[PlanStop]


@dataclass
class Plan:
    routes: list[PlanRoute] = field(default_factory=list)
    unserved: dict[int, str] = field(default_factory=dict)  # patient id -> reason
