import pytest
from fastapi.testclient import TestClient

from app import solver
from app.main import app
from app.plan import Plan, PlanRoute, PlanStop
from app.travel import StraightLineTravel, haversine_m

client = TestClient(app)
HOSPITAL = {"lat": 44.5435, "lon": 15.36214}


def req(patients, vehicles=2):
    return {"hospital": HOSPITAL, "vehicle_count": vehicles, "patients": patients}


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
    body = client.post("/solve", json=req(patients, vehicles=1)).json()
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
