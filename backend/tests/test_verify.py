"""Hand-built invalid plans must each be caught by the verifier."""

from app import config
from app.config import Hours
from app.models import PatientIn
from app.plan import Plan, PlanRoute, PlanStop
from app.verify import verify

H = 7 * 3600  # 07:00 in seconds
MIN = 60
KOMBI = config.VEHICLE_TYPE["kombi"]
KOMBI_WC = config.VEHICLE_TYPE["kombi_wc"]
SANITET = config.VEHICLE_TYPE["sanitet"]
HOURS = Hours.from_hours()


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
    assert verify(patients(), durations(1), Plan([good_route()]), [KOMBI], HOURS) == []


def test_unserved_patient_is_fine():
    assert verify(patients(), durations(1), Plan([], {1: "no_capacity"}), [KOMBI], HOURS) == []


def test_over_capacity():
    n = KOMBI.seats + 1
    stops = [PlanStop("start", None, H - 20 * MIN)]
    t = H
    for pid in range(1, n + 1):
        stops.append(PlanStop("pickup", pid, t))
        t += 5 * MIN
    for pid in range(1, n + 1):
        stops.append(PlanStop("dropoff", pid, t + 40 * MIN))
    stops.append(PlanStop("end", None, t + 40 * MIN))
    out = verify(patients(n), durations(n, 1), Plan([PlanRoute(1, stops)]), [KOMBI], HOURS)
    assert any("seats" in x for x in out)


def test_seats_overloaded_on_kombi_wc():
    n = KOMBI_WC.seats + 1  # 7 walks patients, kombi_wc has 6 seats
    stops = [PlanStop("start", None, H - 20 * MIN)]
    t = H
    for pid in range(1, n + 1):
        stops.append(PlanStop("pickup", pid, t))
        t += 5 * MIN
    for pid in range(1, n + 1):
        stops.append(PlanStop("dropoff", pid, t + 40 * MIN))
    stops.append(PlanStop("end", None, t + 40 * MIN))
    out = verify(patients(n), durations(n, 1), Plan([PlanRoute(1, stops)]), [KOMBI_WC], HOURS)
    assert any("seats" in x for x in out)


def test_ride_too_long():
    r = good_route()
    r.stops[2].time_s += 2 * 3600
    r.stops[3].time_s += 2 * 3600
    assert any("ride time" in x for x in verify(patients(), durations(1), Plan([r]), [KOMBI], HOURS))


def test_arrival_outside_hospital_hours():
    r = good_route(pickup=6 * 3600 + 5 * MIN)  # arrives 06:30, hospital opens 07:00
    assert any("hospital hours" in x for x in verify(patients(), durations(1), Plan([r]), [KOMBI], HOURS))


def test_wheelchair_on_kombi_is_violation():
    out = verify(patients(mobility="wheelchair"), durations(1), Plan([good_route()]), [KOMBI], HOURS)
    assert any("wheelchair" in x for x in out)


def test_wheelchair_on_kombi_wc_is_valid():
    out = verify(patients(mobility="wheelchair"), durations(1), Plan([good_route()]), [KOMBI_WC], HOURS)
    assert out == []


def test_stretcher_on_sanitet_is_valid():
    out = verify(patients(mobility="stretcher"), durations(1), Plan([good_route()]), [SANITET], HOURS)
    assert out == []


def test_hospital_hourly_capacity_exceeded():
    # 3 dropoffs in 07:00-08:00 when limit is 2.
    routes = [good_route(pid=i, pickup=H, vehicle=i) for i in range(1, 4)]
    out = verify(patients(3), durations(3), Plan(routes), [KOMBI, KOMBI, KOMBI], Hours.from_hours(slots_per_hour=2))
    assert any("hospital hour 07:00" in x for x in out)


def test_arrival_after_custom_close_hour_is_violation():
    r = good_route(pickup=13 * 3600 + 5 * MIN)  # arrives 13:30
    out = verify(patients(), durations(1), Plan([r]), [KOMBI], Hours.from_hours(close_hour=13))
    assert any("hospital hours" in x for x in out)


def test_missing_patient():
    out = verify(patients(2), durations(2), Plan([good_route(1)]), [KOMBI], HOURS)
    assert any("patient 2 is missing" in x for x in out)


def test_duplicated_patient():
    out = verify(patients(), durations(1), Plan([good_route(1, H, 1), good_route(1, H, 2)]), [KOMBI, KOMBI], HOURS)
    assert any("picked up 2 times" in x for x in out)
    out = verify(patients(), durations(1), Plan([good_route()], {1: "no_capacity"}), [KOMBI], HOURS)
    assert any("both served and unserved" in x for x in out)


def test_dropoff_before_pickup():
    r = good_route()
    r.stops[1], r.stops[2] = r.stops[2], r.stops[1]
    assert any("without an earlier pickup" in x for x in verify(patients(), durations(1), Plan([r]), [KOMBI], HOURS))


def test_time_inconsistency():
    r = good_route()
    r.stops[2].time_s = r.stops[1].time_s + MIN  # drive of 20 min in 1 min
    assert any("not enough time" in x for x in verify(patients(), durations(1), Plan([r]), [KOMBI], HOURS))


def test_arrival_outside_patient_window():
    # Afternoon patient arriving at 07:25
    afternoon = [PatientIn(id=1, lat=44.7, lon=15.2, mobility="walks", time_window="afternoon")]
    out = verify(afternoon, durations(1), Plan([good_route(pickup=H)]), [KOMBI], HOURS)
    assert any("patient window" in x for x in out)

    # Dijaliza (4 h) with close_hour=15 must arrive by 11:00; 12:25 is a violation
    dijaliza = [PatientIn(id=1, lat=44.7, lon=15.2, mobility="walks", department="dijaliza")]
    out = verify(dijaliza, durations(1), Plan([good_route(pickup=12 * 3600)]), [KOMBI], HOURS)
    assert any("patient window" in x for x in out)


def test_lives_alone_five_min_boarding_is_violation():
    alone = [PatientIn(id=1, lat=44.7, lon=15.2, mobility="walks", lives_alone=True)]
    zero_dur = [[0, 0], [0, 0]]
    r = PlanRoute(
        1,
        [
            PlanStop("start", None, H),
            PlanStop("pickup", 1, H),
            PlanStop("dropoff", 1, H + 5 * MIN),
            PlanStop("end", None, H + 5 * MIN),
        ],
    )
    out = verify(alone, zero_dur, Plan([r]), [KOMBI], HOURS)
    assert any("not enough time" in x for x in out)


def test_driver_route_pickup_after_driver_dropoff_is_violation():
    pts = [
        PatientIn(id=1, lat=44.7, lon=15.2, mobility="walks", own_car=True, takes_others=True, offered_seats=2),
        PatientIn(id=2, lat=44.7, lon=15.2, mobility="walks"),
    ]
    dur = durations(2, 10 * MIN)
    r = PlanRoute(
        2,
        [
            PlanStop("start", None, H),
            PlanStop("pickup", 1, H),
            PlanStop("dropoff", 1, H + 15 * MIN),
            PlanStop("pickup", 2, H + 25 * MIN),
            PlanStop("dropoff", 2, H + 40 * MIN),
            PlanStop("end", None, H + 40 * MIN),
        ],
        driver_patient_id=1,
    )
    out = verify(pts, dur, Plan([r]), [KOMBI], HOURS)
    assert any("after driver 1 dropoff" in x for x in out)


def test_stretcher_passenger_on_driver_route_is_violation():
    pts = [
        PatientIn(id=1, lat=44.7, lon=15.2, mobility="walks", own_car=True, takes_others=True, offered_seats=2),
        PatientIn(id=2, lat=44.7, lon=15.2, mobility="stretcher"),
    ]
    dur = durations(2, 10 * MIN)
    r = PlanRoute(
        2,
        [
            PlanStop("start", None, H),
            PlanStop("pickup", 1, H),
            PlanStop("pickup", 2, H + 15 * MIN),
            PlanStop("dropoff", 1, H + 30 * MIN),
            PlanStop("dropoff", 2, H + 30 * MIN),
            PlanStop("end", None, H + 30 * MIN),
        ],
        driver_patient_id=1,
    )
    out = verify(pts, dur, Plan([r]), [KOMBI], HOURS)
    assert any("stretcher" in x for x in out)


def test_own_car_patient_on_catalogue_vehicle_is_violation():
    pts = [PatientIn(id=1, lat=44.7, lon=15.2, mobility="walks", own_car=True)]
    out = verify(pts, durations(1), Plan([good_route(1, H, 1)]), [KOMBI], HOURS)
    assert any("own-car patient 1 on catalogue vehicle" in x for x in out)
