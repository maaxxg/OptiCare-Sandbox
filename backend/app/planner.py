"""Pre-filter -> travel adapter -> solver -> verifier -> API response."""

import logging

from app import config, solver
from app.models import (
    PatientIn,
    Route,
    Served,
    SolveRequest,
    SolveResponse,
    Stop,
    Unserved,
    VehicleIn,
)
from app.plan import Plan
from app.travel import StraightLineTravel, TravelProvider
from app.verify import verify

log = logging.getLogger("opticare.planner")

BOARDING_S = config.BOARDING_MIN * 60


class PlanVerificationFailed(Exception):
    pass


def get_travel() -> TravelProvider:
    return StraightLineTravel()


def _minutes(seconds: int) -> int:
    return round(seconds / 60)


def prefilter(
    patients: list[PatientIn],
    dur: list[list[int]],
    vehicles: list[VehicleIn],
) -> tuple[dict[int, str], list[int]]:
    vehicle_types = [config.VEHICLE_TYPE[v.type] for v in vehicles]
    has_wheelchair = any(vt.wheelchair >= 1 for vt in vehicle_types)
    has_stretcher = any(vt.stretcher >= 1 for vt in vehicle_types)

    prefiltered: dict[int, str] = {}
    eligible: list[int] = []  # positions in `patients`
    for i, p in enumerate(patients):
        direct = dur[i + 1][0]
        if p.mobility == "wheelchair" and not has_wheelchair:
            prefiltered[p.id] = "no_wheelchair_vehicle"
        elif p.mobility == "stretcher" and not has_stretcher:
            prefiltered[p.id] = "no_stretcher_vehicle"
        elif (
            direct > config.MAX_RIDE_MIN * 60
            or config.VEHICLE_START * 60 + dur[0][i + 1] + BOARDING_S + direct > config.HOSPITAL_CLOSE * 60
            or config.VEHICLE_START * 60 + dur[0][i + 1] + BOARDING_S + direct > config.VEHICLE_END * 60
        ):
            prefiltered[p.id] = "not_reachable"
        else:
            eligible.append(i)
    return prefiltered, eligible


def run(request: SolveRequest, travel: TravelProvider | None = None) -> SolveResponse:
    travel = travel or get_travel()
    patients = request.patients
    # Matrix index: 0 is the hospital, i + 1 is request patient i.
    points = [(request.hospital.lat, request.hospital.lon)] + [(p.lat, p.lon) for p in patients]
    tm = travel.matrix(points)
    dur = tm.durations_s

    vehicle_types = [config.VEHICLE_TYPE[v.type] for v in request.vehicles]
    vehicle_caps = [(vt.seats, vt.wheelchair, vt.stretcher) for vt in vehicle_types]

    prefiltered, eligible = prefilter(patients, dur, request.vehicles)

    if eligible:
        plan = solver.solve(
            [patients[i].id for i in eligible],
            [patients[i].mobility for i in eligible],
            [i + 1 for i in eligible],
            dur,
            tm.distances_m,
            vehicle_caps,
            config.HOSPITAL_SLOTS_PER_HOUR,
        )
    else:
        plan = Plan()
    plan.unserved.update(prefiltered)

    violations = verify(patients, dur, plan, vehicle_types, config.HOSPITAL_SLOTS_PER_HOUR)
    if violations:
        log.error("plan failed verification: %s", violations)
        raise PlanVerificationFailed()

    return _to_response(request, plan, tm.source)


def _to_response(request: SolveRequest, plan: Plan, source: str) -> SolveResponse:
    h = request.hospital
    home = {p.id: p for p in request.patients}
    routes: list[Route] = []
    served: list[Served] = []
    for r in plan.routes:
        stops: list[Stop] = []
        pickup_time: dict[int, int] = {}
        vehicle_dropoffs: list[tuple[int, int]] = []
        for s in r.stops:
            if s.kind == "pickup":
                p = home[s.patient_id]
                lat, lon = p.lat, p.lon
                pickup_time[s.patient_id] = _minutes(s.time_s)
            else:
                lat, lon = h.lat, h.lon
                if s.kind == "dropoff":
                    vehicle_dropoffs.append((s.patient_id, _minutes(s.time_s)))
            stops.append(Stop(kind=s.kind, patient_id=s.patient_id, lat=lat, lon=lon, time=_minutes(s.time_s)))
        routes.append(Route(vehicle=r.vehicle, stops=stops))
        for pid, arrival in vehicle_dropoffs:
            served.append(Served(patient_id=pid, vehicle=r.vehicle, pickup_time=pickup_time[pid], arrival_time=arrival))
    unserved = [Unserved(patient_id=pid, reason=reason) for pid, reason in plan.unserved.items()]
    return SolveResponse(travel_time_source=source, routes=routes, served=served, unserved=unserved)
