"""Hand-built invalid plans must each be caught by the verifier."""

from app import config
from app.models import PatientIn
from app.plan import Plan, PlanRoute, PlanStop
from app.verify import verify

H = 7 * 3600  # 07:00 in seconds
MIN = 60


def patients(n=1, mobility="walks"):
    return [PatientIn(id=i, lat=44.7, lon=15.2, mobility=mobility) for i in range(1, n + 1)]


def durations(n, t=20 * MIN):
    return [[0 if i == j else t for j in range(n + 1)] for i in range(n + 1)]


def good_route(pid=1, pickup=H, vehicle=1):
    drop = pickup + 5 * MIN + 20 * MIN
    return PlanRoute(
        vehicle,
        [
            PlanStop("start", None, pickup - 20 * MIN),
            PlanStop("pickup", pid, pickup),
            PlanStop("dropoff", pid, drop),
            PlanStop("end", None, drop),
        ],
    )


def test_valid_plan_has_no_violations():
    assert verify(patients(), durations(1), Plan([good_route()])) == []


def test_unserved_patient_is_fine():
    assert verify(patients(), durations(1), Plan([], {1: "no_capacity"})) == []


def test_over_capacity():
    n = config.VEHICLE_SEATS + 1
    stops = [PlanStop("start", None, H - 20 * MIN)]
    t = H
    for pid in range(1, n + 1):
        stops.append(PlanStop("pickup", pid, t))
        t += 5 * MIN
    for pid in range(1, n + 1):
        stops.append(PlanStop("dropoff", pid, t + 40 * MIN))
    stops.append(PlanStop("end", None, t + 40 * MIN))
    out = verify(patients(n), durations(n, 1), Plan([PlanRoute(1, stops)]))
    assert any("seats" in x for x in out)


def test_ride_too_long():
    r = good_route()
    r.stops[2].time_s += 2 * 3600
    r.stops[3].time_s += 2 * 3600
    assert any("ride time" in x for x in verify(patients(), durations(1), Plan([r])))


def test_arrival_outside_hospital_hours():
    r = good_route(pickup=6 * 3600 + 5 * MIN)  # arrives 06:30, hospital opens 07:00
    assert any("hospital hours" in x for x in verify(patients(), durations(1), Plan([r])))


def test_wheelchair_served():
    out = verify(patients(mobility="wheelchair"), durations(1), Plan([good_route()]))
    assert any("must not ride" in x for x in out)


def test_missing_patient():
    out = verify(patients(2), durations(2), Plan([good_route(1)]))
    assert any("patient 2 is missing" in x for x in out)


def test_duplicated_patient():
    out = verify(patients(), durations(1), Plan([good_route(1, H, 1), good_route(1, H, 2)]))
    assert any("picked up 2 times" in x for x in out)
    out = verify(patients(), durations(1), Plan([good_route()], {1: "no_capacity"}))
    assert any("both served and unserved" in x for x in out)


def test_dropoff_before_pickup():
    r = good_route()
    r.stops[1], r.stops[2] = r.stops[2], r.stops[1]
    assert any("without an earlier pickup" in x for x in verify(patients(), durations(1), Plan([r])))


def test_time_inconsistency():
    r = good_route()
    r.stops[2].time_s = r.stops[1].time_s + MIN  # drive of 20 min in 1 min
    assert any("not enough time" in x for x in verify(patients(), durations(1), Plan([r])))
