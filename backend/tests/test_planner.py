import pytest
from fastapi.testclient import TestClient

from app import config, planner, solver
from app.config import Hours
from app.main import app
from app.models import HospitalIn, PatientIn, SolveRequest, VehicleIn
from app.plan import Plan, PlanRoute, PlanStop
from app.planner import prefilter
from app.travel import StraightLineTravel, TravelMatrix, haversine_m

client = TestClient(app)
HOSPITAL = {"lat": 44.5435, "lon": 15.36214}


def req(patients, vehicles=None):
    if vehicles is None:
        vehicles = [{"type": "kombi"}, {"type": "kombi"}]
    return {"hospital": HOSPITAL, "vehicles": vehicles, "patients": patients}


def test_haversine_known_distance():
    # One degree of latitude is about 111.2 km.
    assert haversine_m((44.0, 15.0), (45.0, 15.0)) == pytest.approx(111_195, rel=0.005)


def test_straight_line_matrix():
    m = StraightLineTravel().matrix([(44.0, 15.0), (45.0, 15.0)])
    assert m.source == "straight_line"
    assert m.distances_m[0][1] == pytest.approx(111_195 * 1.3, rel=0.005)
    assert m.durations_s[0][1] == pytest.approx(m.distances_m[0][1] / (60 / 3.6), abs=1)


def test_end_to_end_contract_shape():
    r = client.post(
        "/solve",
        json=req(
            [
                {"id": 1, "lat": 44.71, "lon": 15.17, "mobility": "walks"},
                {"id": 2, "lat": 44.62, "lon": 15.5, "mobility": "cane"},
            ]
        ),
    )
    assert r.status_code == 200
    body = r.json()
    assert body["travel_time_source"] == "straight_line"
    assert sorted(s["patient_id"] for s in body["served"]) == [1, 2]
    assert body["unserved"] == []
    route = body["routes"][0]
    assert route["stops"][0]["kind"] == "start" and route["stops"][-1]["kind"] == "end"
    assert {"kind", "patient_id", "lat", "lon", "time"} <= set(route["stops"][0])


def test_every_patient_served_or_unserved_with_reason():
    patients = [
        {"id": 1, "lat": 44.71, "lon": 15.17, "mobility": "walks"},
        {"id": 2, "lat": 44.62, "lon": 15.5, "mobility": "cane"},
        {"id": 3, "lat": 44.6, "lon": 15.3, "mobility": "wheelchair"},
        {"id": 4, "lat": 44.6, "lon": 15.4, "mobility": "stretcher"},
        # Far outside Lika but inside the sanity box: a direct ride exceeds 90 minutes.
        {"id": 5, "lat": 43.6, "lon": 16.7, "mobility": "walks"},
    ]
    body = client.post("/solve", json=req(patients)).json()
    served = [s["patient_id"] for s in body["served"]]
    unserved = {u["patient_id"]: u["reason"] for u in body["unserved"]}
    assert sorted(served + list(unserved)) == [1, 2, 3, 4, 5]
    assert set(served).isdisjoint(unserved)
    assert unserved[3] == "no_wheelchair_vehicle"
    assert unserved[4] == "no_stretcher_vehicle"
    assert unserved[5] == "not_reachable"
    assert sorted(served) == [1, 2]


def test_no_eligible_patient_skips_solver(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("solver must not run")

    monkeypatch.setattr(solver, "solve", boom)
    body = client.post(
        "/solve", json=req([{"id": 1, "lat": 44.6, "lon": 15.3, "mobility": "wheelchair"}])
    ).json()
    assert body["routes"] == [] and body["served"] == []
    assert body["unserved"] == [{"patient_id": 1, "reason": "no_wheelchair_vehicle"}]


def test_too_many_patients_for_vehicles_get_no_capacity():
    # 20 patients each ~65 min from the hospital cannot all fit one kombi in one day.
    patients = [{"id": i, "lat": 44.95, "lon": 15.9 + i * 0.001, "mobility": "walks"} for i in range(1, 21)]
    body = client.post("/solve", json=req(patients, vehicles=[{"type": "kombi"}])).json()
    assert body["unserved"], "expected some unserved patients"
    assert {u["reason"] for u in body["unserved"]} <= {"no_capacity", "not_reachable"}
    assert len(body["served"]) + len(body["unserved"]) == 20


def test_verification_failure_returns_500(monkeypatch):
    def bad_plan(patient_ids, *a, **k):
        # Drop off before the hospital opens: invalid.
        stops = [
            PlanStop("start", None, 6 * 3600),
            PlanStop("pickup", patient_ids[0], 6 * 3600 + 600),
            PlanStop("dropoff", patient_ids[0], 6 * 3600 + 1800),
            PlanStop("end", None, 6 * 3600 + 1800),
        ]
        return Plan([PlanRoute(1, stops)])

    monkeypatch.setattr(solver, "solve", bad_plan)
    r = client.post("/solve", json=req([{"id": 1, "lat": 44.6, "lon": 15.3, "mobility": "walks"}]))
    assert r.status_code == 500
    assert r.json() == {"detail": "plan_verification_failed"}


def test_no_solution_returns_500(monkeypatch):
    def none(*a, **k):
        raise solver.NoSolution()

    monkeypatch.setattr(solver, "solve", none)
    r = client.post("/solve", json=req([{"id": 1, "lat": 44.6, "lon": 15.3, "mobility": "walks"}]))
    assert r.status_code == 500 and r.json() == {"detail": "no_solution"}


def test_prefilter_wheelchair_with_kombi_wc():
    patients = [PatientIn(id=1, lat=44.6, lon=15.3, mobility="wheelchair")]
    dur = [[0, 600], [600, 0]]
    prefiltered, eligible = prefilter(patients, dur, [VehicleIn(type="kombi_wc")], Hours.from_hours())
    assert 1 not in prefiltered
    assert eligible == [0]


def test_prefilter_wheelchair_with_only_kombi():
    patients = [PatientIn(id=1, lat=44.6, lon=15.3, mobility="wheelchair")]
    dur = [[0, 600], [600, 0]]
    prefiltered, eligible = prefilter(patients, dur, [VehicleIn(type="kombi")], Hours.from_hours())
    assert prefiltered.get(1) == "no_wheelchair_vehicle"
    assert eligible == []


def test_prefilter_stretcher_with_sanitet():
    patients = [PatientIn(id=1, lat=44.6, lon=15.3, mobility="stretcher")]
    dur = [[0, 600], [600, 0]]
    prefiltered, eligible = prefilter(patients, dur, [VehicleIn(type="sanitet")], Hours.from_hours())
    assert 1 not in prefiltered
    assert eligible == [0]


def test_prefilter_stretcher_with_only_kombi():
    patients = [PatientIn(id=1, lat=44.6, lon=15.3, mobility="stretcher")]
    dur = [[0, 600], [600, 0]]
    prefiltered, eligible = prefilter(patients, dur, [VehicleIn(type="kombi")], Hours.from_hours())
    assert prefiltered.get(1) == "no_stretcher_vehicle"
    assert eligible == []


def test_prefilter_wheelchair_reaches_solver_when_kombi_wc_present(monkeypatch):
    called = []

    def fake_solve(patient_ids, *a, **k):
        called.extend(patient_ids)
        return Plan()

    monkeypatch.setattr(solver, "solve", fake_solve)
    client.post(
        "/solve",
        json=req(
            [{"id": 1, "lat": 44.6, "lon": 15.3, "mobility": "wheelchair"}],
            vehicles=[{"type": "kombi_wc"}],
        ),
    )
    assert called == [1]


def test_wheelchair_and_walking_with_mixed_fleet():
    body = client.post(
        "/solve",
        json=req(
            [
                {"id": 1, "lat": 44.71, "lon": 15.17, "mobility": "wheelchair"},
                {"id": 2, "lat": 44.62, "lon": 15.5, "mobility": "walks"},
            ],
            vehicles=[{"type": "kombi"}, {"type": "kombi_wc"}],
        ),
    ).json()
    assert body["unserved"] == []
    by_id = {s["patient_id"]: s for s in body["served"]}
    assert set(by_id) == {1, 2}
    assert by_id[1]["vehicle"] == 2  # kombi_wc


def test_stretcher_with_mixed_fleet():
    body = client.post(
        "/solve",
        json=req(
            [{"id": 1, "lat": 44.71, "lon": 15.17, "mobility": "stretcher"}],
            vehicles=[{"type": "kombi"}, {"type": "sanitet"}],
        ),
    ).json()
    assert body["unserved"] == []
    assert body["served"][0]["vehicle"] == 2  # sanitet


def test_sanitet_carries_stretcher_and_walking_companion():
    body = client.post(
        "/solve",
        json=req(
            [
                {"id": 1, "lat": 44.71, "lon": 15.17, "mobility": "stretcher"},
                {"id": 2, "lat": 44.71, "lon": 15.18, "mobility": "walks"},
            ],
            vehicles=[{"type": "sanitet"}],
        ),
    ).json()
    assert body["unserved"] == []
    assert sorted(s["patient_id"] for s in body["served"]) == [1, 2]


def test_wheelchair_with_kombi_only_prefiltered():
    body = client.post(
        "/solve",
        json=req(
            [{"id": 1, "lat": 44.6, "lon": 15.3, "mobility": "wheelchair"}],
            vehicles=[{"type": "kombi"}],
        ),
    ).json()
    assert body["served"] == []
    assert body["unserved"] == [{"patient_id": 1, "reason": "no_wheelchair_vehicle"}]


def test_hospital_slots_per_hour_cap():
    from collections import Counter

    patients = [
        {"id": i, "lat": 44.544 + i * 0.0005, "lon": 15.363, "mobility": "walks"}
        for i in range(1, 13)
    ]
    payload = req(patients, vehicles=[{"type": "kombi"}, {"type": "kombi"}])
    payload["hospital"] = {**HOSPITAL, "slots_per_hour": 2}
    r = client.post("/solve", json=payload)
    assert r.status_code == 200
    body = r.json()
    assert len(body["served"]) + len(body["unserved"]) == 12
    assert {u["reason"] for u in body["unserved"]} <= {"no_capacity"}
    per_hour = Counter(min(s["arrival_time"] // 60, 14) for s in body["served"])
    assert all(count <= 2 for count in per_hour.values()), per_hour


def test_close_hour_caps_dropoffs():
    patients = [
        {"id": i, "lat": 44.544 + i * 0.0005, "lon": 15.363, "mobility": "walks"}
        for i in range(1, 10)
    ]
    payload = req(patients, vehicles=[{"type": "kombi"}])
    payload["hospital"] = {**HOSPITAL, "close_hour": 13}
    r = client.post("/solve", json=payload)
    assert r.status_code == 200
    body = r.json()
    assert body["served"], "expected at least one served patient"
    assert all(s["arrival_time"] <= 13 * 60 for s in body["served"])
    for route in body["routes"]:
        assert all(stop["time"] <= 13 * 60 for stop in route["stops"])


def test_prefilter_dijaliza_afternoon_no_time_slot():
    patients = [
        PatientIn(id=1, lat=44.6, lon=15.3, mobility="walks", department="dijaliza", time_window="afternoon")
    ]
    dur = [[0, 600], [600, 0]]
    prefiltered, eligible = prefilter(patients, dur, [VehicleIn(type="kombi")], Hours.from_hours(close_hour=15))
    assert prefiltered == {1: "no_time_slot"}
    assert eligible == []


def test_time_windows_department_and_lives_alone_end_to_end():
    payload = req(
        [
            {"id": 1, "lat": 44.62, "lon": 15.5, "mobility": "walks", "time_window": "morning"},
            {"id": 2, "lat": 44.62, "lon": 15.51, "mobility": "walks", "time_window": "afternoon"},
            {
                "id": 3,
                "lat": 44.71,
                "lon": 15.17,
                "mobility": "walks",
                "department": "dijaliza",
                "lives_alone": True,
            },
        ],
        vehicles=[{"type": "kombi"}, {"type": "kombi"}],
    )
    r = client.post("/solve", json=payload)
    assert r.status_code == 200
    body = r.json()
    assert body["unserved"] == []
    by_id = {s["patient_id"]: s for s in body["served"]}
    assert by_id[1]["arrival_time"] <= 12 * 60
    assert by_id[2]["arrival_time"] >= 12 * 60
    assert by_id[3]["arrival_time"] <= (15 - 4) * 60
    assert by_id[3]["arrival_time"] - by_id[3]["pickup_time"] >= 10


def test_own_car_no_passengers():
    p = {"id": 1, "lat": 44.71, "lon": 15.17, "mobility": "walks", "own_car": True}
    r = client.post("/solve", json=req([p], vehicles=[{"type": "kombi"}]))
    assert r.status_code == 200
    body = r.json()
    assert body["unserved"] == []
    assert len(body["routes"]) == 1
    route = body["routes"][0]
    assert route["driver_patient_id"] == 1
    assert route["vehicle"] == 2
    assert route["stops"][0]["kind"] == "start"
    assert route["stops"][0]["lat"] == pytest.approx(p["lat"])
    assert route["stops"][0]["lon"] == pytest.approx(p["lon"])
    assert body["served"][0]["vehicle"] == 2


def test_patient_driver_takes_compatible_neighbours():
    # Driver + 3 walks neighbours (~30 km from Gospić hospital), 1 kombi at hospital.
    # Neighbours 2 and 3 lie along the driver's route to hospital; 4 is off to the west,
    # so the kombi taking 4 would detour to pick up 2 and 3, whereas the driver takes them.
    patients = [
        {
            "id": 1,
            "lat": 44.87,
            "lon": 15.23,
            "mobility": "walks",
            "own_car": True,
            "takes_others": True,
            "offered_seats": 2,
        },
        {"id": 2, "lat": 44.868, "lon": 15.232, "mobility": "walks"},
        {"id": 3, "lat": 44.866, "lon": 15.234, "mobility": "walks"},
        {"id": 4, "lat": 44.87, "lon": 15.10, "mobility": "walks"},
    ]
    r = client.post("/solve", json=req(patients, vehicles=[{"type": "kombi"}]))
    assert r.status_code == 200
    body = r.json()
    assert body["unserved"] == []
    driver_routes = [rt for rt in body["routes"] if rt["driver_patient_id"] == 1]
    assert len(driver_routes) == 1
    pickups = [st["patient_id"] for st in driver_routes[0]["stops"] if st["kind"] == "pickup"]
    passengers = [pid for pid in pickups if pid != 1]
    assert 1 <= len(passengers) <= 2


def test_wheelchair_neighbour_never_on_patient_driver_route():
    patients = [
        {
            "id": 1,
            "lat": 44.87,
            "lon": 15.23,
            "mobility": "walks",
            "own_car": True,
            "takes_others": True,
            "offered_seats": 2,
        },
        {"id": 2, "lat": 44.871, "lon": 15.231, "mobility": "wheelchair"},
    ]
    r = client.post("/solve", json=req(patients, vehicles=[{"type": "kombi_wc"}]))
    assert r.status_code == 200
    body = r.json()
    assert body["unserved"] == []
    driver_routes = [rt for rt in body["routes"] if rt["driver_patient_id"] == 1]
    assert len(driver_routes) == 1
    pickups = [st["patient_id"] for st in driver_routes[0]["stops"] if st["kind"] == "pickup"]
    assert 2 not in pickups


def test_patient_driver_same_coords_passenger_driver_picked_up_first():
    patients = [
        {
            "id": 1,
            "lat": 44.87,
            "lon": 15.23,
            "mobility": "walks",
            "own_car": True,
            "takes_others": True,
            "offered_seats": 1,
        },
        {"id": 2, "lat": 44.87, "lon": 15.23, "mobility": "walks"},
    ]
    r = client.post("/solve", json=req(patients, vehicles=[{"type": "kombi"}]))
    assert r.status_code == 200
    body = r.json()
    assert body["unserved"] == []
    driver_routes = [rt for rt in body["routes"] if rt["driver_patient_id"] == 1]
    assert len(driver_routes) == 1
    stops = driver_routes[0]["stops"]
    assert stops[1]["kind"] == "pickup"
    assert stops[1]["patient_id"] == 1
    assert any(st["kind"] == "pickup" and st["patient_id"] == 2 for st in stops)


def test_unroutable_walks_patient_is_snapped_and_included(monkeypatch):
    orig = (44.71, 15.17)
    snapped = (44.712, 15.172)
    offroad_s = round(haversine_m(orig, snapped) / (config.OFFROAD_SPEED_KMH * 1000 / 3600))
    assert offroad_s > 0

    captured: dict = {}

    class FakeSnapTravel:
        def __init__(self):
            self.matrix_calls = 0

        def matrix(self, points):
            self.matrix_calls += 1
            n = len(points)
            dur = [[0 if i == j else 600 for j in range(n)] for i in range(n)]
            dist = [[0 if i == j else 10000 for j in range(n)] for i in range(n)]
            if points[1] == orig:
                return TravelMatrix(dur, dist, "road", unroutable=frozenset({1}))
            return TravelMatrix(dur, dist, "road", unroutable=frozenset())

        def snap(self, points, radius_m=config.ORS_SNAP_RADIUS_M):
            assert points == [orig]
            return [snapped]

        def route_geometry(self, points, timeout_s=None):
            captured["geom_waypoints"] = points
            return list(points)

    orig_solve = solver.solve
    orig_verify = planner.verify

    def spy_solve(patient_ids, mobility, loc_idx, dur, dist, *a, **k):
        captured["solve_dur"] = dur
        return orig_solve(patient_ids, mobility, loc_idx, dur, dist, *a, **k)

    def spy_verify(patients, dur, plan, *a, **k):
        captured["verify_dur"] = dur
        return orig_verify(patients, dur, plan, *a, **k)

    monkeypatch.setattr(solver, "solve", spy_solve)
    monkeypatch.setattr(planner, "verify", spy_verify)

    travel = FakeSnapTravel()
    request = SolveRequest(
        hospital=HospitalIn(lat=44.5435, lon=15.36214),
        vehicles=[VehicleIn(type="kombi")],
        patients=[PatientIn(id=1, lat=orig[0], lon=orig[1], mobility="walks")],
    )
    resp = planner.run(request, travel=travel)

    assert travel.matrix_calls == 2
    assert [s.patient_id for s in resp.served] == [1]
    assert resp.unserved == []
    pickup = next(s for s in resp.routes[0].stops if s.kind == "pickup")
    assert pickup.road_point == snapped
    assert captured["geom_waypoints"][1] == snapped
    assert captured["solve_dur"] == captured["verify_dur"]
    assert captured["solve_dur"][0][1] == 600 + offroad_s
    assert captured["solve_dur"][1][0] == 600 + offroad_s


@pytest.mark.parametrize("mobility", ["wheelchair", "stretcher"])
def test_unroutable_assisted_patient_beyond_offroad_max_remains_no_road(mobility):
    orig = (44.71, 15.17)
    far_snapped = (44.72, 15.17)  # ~1.1 km > OFFROAD_ASSISTED_MAX_M (350 m)

    class FakeSnapTravel:
        def matrix(self, points):
            n = len(points)
            dur = [[0 if i == j else 600 for j in range(n)] for i in range(n)]
            dist = [[0 if i == j else 10000 for j in range(n)] for i in range(n)]
            return TravelMatrix(dur, dist, "road", unroutable=frozenset({1}))

        def snap(self, points, radius_m=config.ORS_SNAP_RADIUS_M):
            return [far_snapped]

    request = SolveRequest(
        hospital=HospitalIn(lat=44.5435, lon=15.36214),
        vehicles=[VehicleIn(type="kombi_wc"), VehicleIn(type="sanitet")],
        patients=[PatientIn(id=1, lat=orig[0], lon=orig[1], mobility=mobility)],
    )
    resp = planner.run(request, travel=FakeSnapTravel())
    assert resp.served == []
    assert [(u.patient_id, u.reason) for u in resp.unserved] == [(1, "no_road")]


def test_snap_not_called_when_no_unroutable_patients():
    class SpyRoadTravel:
        def matrix(self, points):
            n = len(points)
            dur = [[0 if i == j else 600 for j in range(n)] for i in range(n)]
            dist = [[0 if i == j else 10000 for j in range(n)] for i in range(n)]
            return TravelMatrix(dur, dist, "road", unroutable=frozenset())

        def snap(self, points, radius_m=config.ORS_SNAP_RADIUS_M):
            raise AssertionError("snap must not be called when unroutable is empty")

    request = SolveRequest(
        hospital=HospitalIn(lat=44.5435, lon=15.36214),
        vehicles=[VehicleIn(type="kombi")],
        patients=[PatientIn(id=1, lat=44.71, lon=15.17, mobility="walks")],
    )
    resp = planner.run(request, travel=SpyRoadTravel())
    assert [s.patient_id for s in resp.served] == [1]


def test_snap_fallback_to_straight_line_on_second_matrix_clears_road_point():
    orig = (44.71, 15.17)
    snapped = (44.712, 15.172)

    class FallbackOnSecondMatrix:
        def __init__(self):
            self.calls = 0

        def matrix(self, points):
            self.calls += 1
            if self.calls == 1:
                n = len(points)
                dur = [[0 if i == j else 600 for j in range(n)] for i in range(n)]
                dist = [[0 if i == j else 10000 for j in range(n)] for i in range(n)]
                return TravelMatrix(dur, dist, "road", unroutable=frozenset({1}))
            return StraightLineTravel().matrix(points)

        def snap(self, points, radius_m=config.ORS_SNAP_RADIUS_M):
            return [snapped]

    request = SolveRequest(
        hospital=HospitalIn(lat=44.5435, lon=15.36214),
        vehicles=[VehicleIn(type="kombi")],
        patients=[PatientIn(id=1, lat=orig[0], lon=orig[1], mobility="walks")],
    )
    resp = planner.run(request, travel=FallbackOnSecondMatrix())
    assert resp.travel_time_source == "straight_line"
    assert [s.patient_id for s in resp.served] == [1]
    assert resp.unserved == []
    pickup = next(s for s in resp.routes[0].stops if s.kind == "pickup")
    assert pickup.road_point is None


def test_hospital_capacity_overflow_with_plenty_of_vehicles(monkeypatch):
    monkeypatch.setattr(config, "SOLVER_TIME_LIMIT_S", 10)
    patients = [
        {
            "id": i,
            "lat": 44.5 + (i % 7) * 0.03,
            "lon": 15.2 + (i % 5) * 0.04,
            "mobility": "walks",
            "time_window": ("any", "morning", "afternoon")[i % 3],
            "own_car": i % 10 == 0,
            "takes_others": i % 10 == 0,
            "offered_seats": 3 if i % 10 == 0 else 0,
        }
        for i in range(1, 41)
    ]
    body = {
        "hospital": {**HOSPITAL, "open_hour": 7, "close_hour": 15, "slots_per_hour": 2},
        "vehicles": [{"type": "kombi"}] * 5,
        "patients": patients,
    }
    r = client.post("/solve", json=body)
    assert r.status_code == 200
    resp = r.json()
    assert 1 <= len(resp["served"]) <= 16
    assert len(resp["served"]) + len(resp["unserved"]) == 40
    assert {u["reason"] for u in resp["unserved"]} <= {"no_capacity", "no_slot"}

    by_hour: dict[int, int] = {}
    for s in resp["served"]:
        h = min(s["arrival_time"] // 60, 14)
        by_hour[h] = by_hour.get(h, 0) + 1
    assert all(count <= 2 for count in by_hour.values())


def test_hospital_capacity_slots_1_with_50_patients(monkeypatch):
    monkeypatch.setattr(config, "SOLVER_TIME_LIMIT_S", 10)
    patients = [
        {
            "id": i,
            "lat": 44.48 + (i % 8) * 0.03,
            "lon": 15.18 + (i % 6) * 0.04,
            "mobility": "walks",
            "time_window": ("any", "morning", "afternoon")[i % 3],
            "own_car": i % 7 == 0,
            "takes_others": i % 7 == 0,
            "offered_seats": 3 if i % 7 == 0 else 0,
        }
        for i in range(1, 51)
    ]
    body = {
        "hospital": {**HOSPITAL, "open_hour": 7, "close_hour": 15, "slots_per_hour": 1},
        "vehicles": [{"type": "kombi"}] * 5,
        "patients": patients,
    }
    r = client.post("/solve", json=body)
    assert r.status_code == 200
    resp = r.json()
    assert 1 <= len(resp["served"]) <= 8
    assert len(resp["served"]) + len(resp["unserved"]) == 50
    assert {u["reason"] for u in resp["unserved"]} <= {"no_capacity", "no_slot"}
    by_hour: dict[int, int] = {}
    for s in resp["served"]:
        h = min(s["arrival_time"] // 60, 14)
        by_hour[h] = by_hour.get(h, 0) + 1
    assert all(count <= 1 for count in by_hour.values())


def _stop(kind, pid=None):
    return planner.Stop(kind=kind, patient_id=pid, lat=0, lon=0, time=0)


def test_summarize_trips_and_km():
    two_trip = planner.Route(
        vehicle=1,
        distance_m=30000,
        stops=[
            _stop("start"),
            _stop("pickup", 1), _stop("pickup", 2), _stop("dropoff", 1), _stop("dropoff", 2),
            _stop("pickup", 3), _stop("dropoff", 3),
            _stop("end"),
        ],
    )
    driver = planner.Route(
        vehicle=2,
        driver_patient_id=4,
        distance_m=9000,
        stops=[_stop("start"), _stop("pickup", 5), _stop("dropoff", 4), _stop("dropoff", 5), _stop("end")],
    )
    s = planner.summarize([two_trip, driver], served=5, total=6)
    assert (s.trips, s.trips_one_per_patient, s.distance_m, s.served, s.total) == (3, 5, 30000, 5, 6)


def test_solve_response_has_summary():
    req = SolveRequest(
        hospital=HospitalIn(lat=44.55, lon=15.37),
        vehicles=[VehicleIn(type="kombi")],
        patients=[
            PatientIn(id=1, lat=44.6, lon=15.4, mobility="walks"),
            PatientIn(id=2, lat=44.65, lon=15.3, mobility="walks"),
        ],
    )
    res = planner.run(req, StraightLineTravel())
    assert res.summary.served + len(res.unserved) == res.summary.total == 2
    assert res.summary.distance_m == sum(r.distance_m for r in res.routes) > 0


def test_trim_departures_moves_start_to_just_before_first_pickup():
    dur = [[0, 600], [600, 0]]
    plan = Plan(
        routes=[
            PlanRoute(
                1,
                [
                    PlanStop("start", None, 6 * 3600),
                    PlanStop("pickup", 1, 9 * 3600),
                    PlanStop("dropoff", 1, 9 * 3600 + 1200),
                    PlanStop("end", None, 9 * 3600 + 1200),
                ],
            )
        ]
    )
    planner._trim_departures(plan, dur, {1: 1})
    assert plan.routes[0].stops[0].time_s == 9 * 3600 - 600


def test_depart_time_lies_between_arrival_and_next_stop():
    payload = req(
        [
            {"id": 1, "lat": 44.71, "lon": 15.17, "mobility": "walks"},
            {"id": 2, "lat": 44.62, "lon": 15.5, "mobility": "cane", "own_car": True, "takes_others": True, "offered_seats": 2},
            {"id": 3, "lat": 44.6, "lon": 15.3, "mobility": "walks", "time_window": "afternoon"},
            {"id": 4, "lat": 44.64, "lon": 15.45, "mobility": "walks", "lives_alone": True},
        ],
        vehicles=[{"type": "kombi"}],
    )
    body = client.post("/solve", json=payload).json()
    assert body["routes"]
    for route in body["routes"]:
        stops = route["stops"]
        assert stops[-1]["depart_time"] is None
        for a, b in zip(stops, stops[1:]):
            assert a["time"] <= a["depart_time"] <= b["time"]
