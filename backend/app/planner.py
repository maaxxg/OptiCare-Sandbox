"""Pre-filter -> travel adapter -> solver -> verifier -> API response."""

import logging
import time

from app import config, solver
from app.models import (
    PatientIn,
    Route,
    Served,
    SolveRequest,
    SolveResponse,
    Stop,
    Summary,
    Unserved,
    VehicleIn,
)
from app.plan import PatientWindow, Plan, patient_window
from app.travel import (
    FallbackTravel,
    OrsTravel,
    Point,
    StraightLineTravel,
    TravelMatrix,
    TravelProvider,
    haversine_m,
)
from app.verify import verify

log = logging.getLogger("opticare.planner")


class PlanVerificationFailed(Exception):
    pass


_ors_travel: OrsTravel | None = None
_ors_key: str = ""


def get_travel() -> TravelProvider:
    global _ors_travel, _ors_key
    key = config.ORS_API_KEY
    if not key:
        return StraightLineTravel()
    if _ors_travel is None or _ors_key != key:
        _ors_travel = OrsTravel(key)
        _ors_key = key
    return FallbackTravel(_ors_travel, StraightLineTravel())


def _minutes(seconds: int) -> int:
    return round(seconds / 60)


def prefilter(
    patients: list[PatientIn],
    dur: list[list[int]],
    vehicles: list[VehicleIn],
    hours: config.Hours,
    unroutable: frozenset[int] = frozenset(),
    windows: list[PatientWindow] | None = None,
) -> tuple[dict[int, str], list[int]]:
    if windows is None:
        windows = [patient_window(p, hours) for p in patients]
    vehicle_types = [config.VEHICLE_TYPE[v.type] for v in vehicles]
    has_wheelchair = any(vt.wheelchair >= 1 for vt in vehicle_types)
    has_stretcher = any(vt.stretcher >= 1 for vt in vehicle_types)

    prefiltered: dict[int, str] = {}
    eligible: list[int] = []  # positions in `patients`
    for i, p in enumerate(patients):
        matrix_idx = i + 1
        direct = dur[matrix_idx][0]
        w = windows[i]
        if matrix_idx in unroutable:
            prefiltered[p.id] = "no_road"
        elif w.latest_s < w.earliest_s:
            prefiltered[p.id] = "no_time_slot"
        elif not p.own_car and p.mobility == "wheelchair" and not has_wheelchair:
            prefiltered[p.id] = "no_wheelchair_vehicle"
        elif not p.own_car and p.mobility == "stretcher" and not has_stretcher:
            prefiltered[p.id] = "no_stretcher_vehicle"
        elif (
            direct > config.MAX_RIDE_MIN * 60
            or hours.vehicle_start_s + dur[0][matrix_idx] + w.boarding_s + direct > w.latest_s
            or hours.vehicle_start_s + dur[0][matrix_idx] + w.boarding_s + direct > hours.vehicle_end_s
        ):
            prefiltered[p.id] = "not_reachable"
        else:
            eligible.append(i)
    return prefiltered, eligible


def _snap_unroutable(
    patients: list[PatientIn],
    points: list[Point],
    tm: TravelMatrix,
    travel: TravelProvider,
) -> tuple[TravelMatrix, list[list[int]], list[list[int]], frozenset[int], dict[int, Point]]:
    if tm.source != "road" or not tm.unroutable:
        return tm, tm.durations_s, tm.distances_m, tm.unroutable, {}
    snap_fn = getattr(travel, "snap", None)
    if snap_fn is None:
        return tm, tm.durations_s, tm.distances_m, tm.unroutable, {}

    unroutable_indices = sorted(tm.unroutable)
    snapped_list = snap_fn([points[idx] for idx in unroutable_indices], radius_m=config.ORS_SNAP_RADIUS_M)

    offroad_speed_ms = config.OFFROAD_SPEED_KMH * 1000 / 3600
    road_points: dict[int, Point] = {}
    offroad_s: dict[int, int] = {}
    offroad_m: dict[int, int] = {}
    still_unroutable: set[int] = set()
    new_points = list(points)

    for idx, snapped in zip(unroutable_indices, snapped_list):
        p = patients[idx - 1]
        orig = (p.lat, p.lon)
        if snapped is None:
            still_unroutable.add(idx)
            continue
        dist_m = haversine_m(orig, snapped)
        if p.mobility in ("wheelchair", "stretcher") and dist_m > config.OFFROAD_ASSISTED_MAX_M:
            still_unroutable.add(idx)
            continue
        new_points[idx] = snapped
        road_points[p.id] = snapped
        offroad_s[idx] = round(dist_m / offroad_speed_ms)
        offroad_m[idx] = round(dist_m)

    if not offroad_s:
        return tm, tm.durations_s, tm.distances_m, tm.unroutable, {}

    tm = travel.matrix(new_points)
    if tm.source != "road":
        return tm, tm.durations_s, tm.distances_m, frozenset(), {}

    for idx in tm.unroutable:
        offroad_s.pop(idx, None)
        offroad_m.pop(idx, None)
        road_points.pop(patients[idx - 1].id, None)

    n = len(new_points)
    dur = [
        [
            tm.durations_s[i][j] + (0 if i == j else offroad_s.get(i, 0) + offroad_s.get(j, 0))
            for j in range(n)
        ]
        for i in range(n)
    ]
    dist = [
        [
            tm.distances_m[i][j] + (0 if i == j else offroad_m.get(i, 0) + offroad_m.get(j, 0))
            for j in range(n)
        ]
        for i in range(n)
    ]
    return tm, dur, dist, tm.unroutable | frozenset(still_unroutable), road_points


def run(request: SolveRequest, travel: TravelProvider | None = None) -> SolveResponse:
    travel = travel or get_travel()
    patients = request.patients
    h = request.hospital
    hours = config.Hours.from_hours(h.open_hour, h.close_hour, h.slots_per_hour)
    # Matrix index: 0 is the hospital, i + 1 is request patient i.
    points = [(h.lat, h.lon)] + [(p.lat, p.lon) for p in patients]
    tm = travel.matrix(points)
    tm, dur, dist, unroutable, road_points = _snap_unroutable(patients, points, tm, travel)

    vehicle_types = [config.VEHICLE_TYPE[v.type] for v in request.vehicles]
    vehicle_caps = [(vt.seats, vt.wheelchair, vt.stretcher) for vt in vehicle_types]
    windows = [patient_window(p, hours) for p in patients]

    prefiltered, eligible = prefilter(patients, dur, request.vehicles, hours, unroutable, windows)

    if eligible:
        plan = solver.solve(
            [patients[i].id for i in eligible],
            [patients[i].mobility for i in eligible],
            [i + 1 for i in eligible],
            dur,
            dist,
            vehicle_caps,
            hours,
            patient_windows=[windows[i] for i in eligible],
            patient_own_car=[patients[i].own_car for i in eligible],
            patient_offered_seats=[patients[i].offered_seats for i in eligible],
        )
    else:
        plan = Plan()
    plan.unserved.update(prefiltered)
    _trim_departures(plan, dur, {p.id: i + 1 for i, p in enumerate(patients)})

    violations = verify(patients, dur, plan, vehicle_types, hours)
    if violations:
        log.error("plan failed verification: %s", violations)
        raise PlanVerificationFailed()

    response = _to_response(request, plan, tm.source, road_points, dist, dur)
    if tm.source == "road":
        _attach_geometries(response.routes, travel)
    return response


def _trim_departures(plan: Plan, dur: list[list[int]], index: dict[int, int]) -> None:
    """The time dimension has slack, so a route may start long before its first pickup.
    Move the start to exactly travel time before the first pickup (never earlier)."""
    for r in plan.routes:
        if len(r.stops) < 2 or r.stops[1].kind != "pickup":
            continue
        start_loc = index[r.driver_patient_id] if r.driver_patient_id is not None else 0
        first = r.stops[1]
        latest_start = first.time_s - dur[start_loc][index[first.patient_id]]
        r.stops[0].time_s = max(r.stops[0].time_s, latest_start)


def _attach_geometries(routes: list[Route], travel: TravelProvider) -> None:
    geom_fn = getattr(travel, "route_geometry", None)
    if geom_fn is None:
        return
    deadline = time.monotonic() + config.ORS_GEOMETRY_BUDGET_S
    for route in routes:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        waypoints = [s.road_point or (s.lat, s.lon) for s in route.stops]
        route.geometry = geom_fn(waypoints, timeout_s=min(config.ORS_TIMEOUT_S, remaining))


def _to_response(
    request: SolveRequest,
    plan: Plan,
    source: str,
    road_points: dict[int, Point] | None = None,
    dist: list[list[int]] | None = None,
    dur: list[list[int]] | None = None,
) -> SolveResponse:
    h = request.hospital
    index = {p.id: i + 1 for i, p in enumerate(request.patients)}
    home = {p.id: p for p in request.patients}
    road_pts = road_points or {}
    routes: list[Route] = []
    served: list[Served] = []
    for r in plan.routes:
        stops: list[Stop] = []
        pickup_time: dict[int, int] = {}
        vehicle_dropoffs: list[tuple[int, int]] = []
        for s in r.stops:
            road_point: Point | None = None
            if s.kind == "pickup":
                p = home[s.patient_id]
                lat, lon = p.lat, p.lon
                road_point = road_pts.get(s.patient_id)
                pickup_time[s.patient_id] = _minutes(s.time_s)
            elif s.kind == "start" and r.driver_patient_id is not None:
                p = home[r.driver_patient_id]
                lat, lon = p.lat, p.lon
                road_point = road_pts.get(r.driver_patient_id)
            else:
                lat, lon = h.lat, h.lon
                if s.kind == "dropoff":
                    vehicle_dropoffs.append((s.patient_id, _minutes(s.time_s)))
            stops.append(
                Stop(
                    kind=s.kind,
                    patient_id=s.patient_id,
                    lat=lat,
                    lon=lon,
                    time=_minutes(s.time_s),
                    road_point=road_point,
                )
            )
        if dur is not None:
            _set_depart_times(r, stops, index, dur)
        distance_m = _route_distance_m(r, index, dist) if dist is not None else 0
        routes.append(
            Route(vehicle=r.vehicle, driver_patient_id=r.driver_patient_id, stops=stops, distance_m=distance_m)
        )
        for pid, arrival in vehicle_dropoffs:
            served.append(Served(patient_id=pid, vehicle=r.vehicle, pickup_time=pickup_time[pid], arrival_time=arrival))
    unserved = [Unserved(patient_id=pid, reason=reason) for pid, reason in plan.unserved.items()]
    summary = summarize(routes, len(served), len(request.patients))
    return SolveResponse(
        travel_time_source=source, routes=routes, served=served, unserved=unserved, summary=summary
    )


def _set_depart_times(route, stops: list[Stop], index: dict[int, int], dur: list[list[int]]) -> None:
    """When the vehicle leaves each stop: next arrival minus the solver's travel time,
    never before it arrived. Lets a client tell waiting from driving. Same location rule as verify.py."""
    start_loc = index[route.driver_patient_id] if route.driver_patient_id is not None else 0

    def loc(s) -> int:
        if s.kind == "start":
            return start_loc
        return index[s.patient_id] if s.kind == "pickup" else 0

    for i in range(len(stops) - 1):
        travel_min = _minutes(dur[loc(route.stops[i])][loc(route.stops[i + 1])])
        stops[i].depart_time = max(stops[i].time, stops[i + 1].time - travel_min)


def _route_distance_m(route, index: dict[int, int], dist: list[list[int]]) -> int:
    """Sum of leg distances; same location rule as verify.py."""
    start_loc = index[route.driver_patient_id] if route.driver_patient_id is not None else 0

    def loc(s) -> int:
        if s.kind == "start":
            return start_loc
        return index[s.patient_id] if s.kind == "pickup" else 0

    return sum(dist[loc(a)][loc(b)] for a, b in zip(route.stops, route.stops[1:]))


def summarize(routes: list[Route], served: int, total: int) -> Summary:
    """Headline numbers. Km counts hospital vehicles only (patient-driver cars excluded).
    A trip is a run of consecutive dropoff stops (one arrival group at the hospital)."""
    trips = 0
    for r in routes:
        prev_dropoff = False
        for s in r.stops:
            is_drop = s.kind == "dropoff"
            if is_drop and not prev_dropoff:
                trips += 1
            prev_dropoff = is_drop
    distance_m = sum(r.distance_m for r in routes if r.driver_patient_id is None)
    return Summary(
        served=served, total=total, distance_m=distance_m, trips=trips, trips_one_per_patient=served
    )
