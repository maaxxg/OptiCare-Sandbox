"""Internal plan representation: times in seconds since midnight. The solver produces it,
the verifier checks it, the planner converts it to the API response."""

from dataclasses import dataclass, field
from typing import Literal

from app import config
from app.models import PatientIn


@dataclass(frozen=True)
class PatientWindow:
    earliest_s: int
    latest_s: int
    boarding_s: int


def patient_window(p: PatientIn, hours: config.Hours) -> PatientWindow:
    """Compute arrival window and boarding duration in seconds for a patient."""
    duration_s = config.DEPARTMENT[p.department].duration_min * 60
    noon_s = config.NOON_HOUR * 3600
    earliest_s = noon_s if p.time_window == "afternoon" else hours.open_s
    latest_s = min(
        hours.close_s - duration_s,
        noon_s if p.time_window == "morning" else hours.close_s,
    )
    boarding_s = (config.BOARDING_ALONE_MIN if p.lives_alone else config.BOARDING_MIN) * 60
    return PatientWindow(earliest_s=earliest_s, latest_s=latest_s, boarding_s=boarding_s)


@dataclass
class PlanStop:
    kind: Literal["start", "pickup", "dropoff", "end"]
    patient_id: int | None
    time_s: int


@dataclass
class PlanRoute:
    vehicle: int  # 1-based
    stops: list[PlanStop]
    driver_patient_id: int | None = None


@dataclass
class Plan:
    routes: list[PlanRoute] = field(default_factory=list)
    unserved: dict[int, str] = field(default_factory=dict)  # patient id -> reason
