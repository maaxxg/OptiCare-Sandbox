import copy

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

VALID = {
    "hospital": {"lat": 44.5435, "lon": 15.36214},
    "vehicles": [{"type": "kombi"}, {"type": "kombi"}],
    "patients": [{"id": 1, "lat": 44.71, "lon": 15.17, "mobility": "walks", "day": 0}],
}


def post(mutate=None):
    body = copy.deepcopy(VALID)
    if mutate:
        mutate(body)
    return client.post("/solve", json=body)


def test_health():
    assert client.get("/health").json() == {"ok": True}


def test_valid_request_passes_validation():
    # A valid request passes validation and gets a plan.
    assert post().status_code == 200


def test_day_defaults_to_zero():
    r = post(lambda b: b["patients"][0].pop("day"))
    assert r.status_code == 200


def test_max_patients_accepted():
    def many(b):
        b["patients"] = [
            {"id": i, "lat": 44.7, "lon": 15.2, "mobility": "walks"} for i in range(1, 51)
        ]

    assert post(many).status_code == 200


def test_too_many_patients():
    def many(b):
        b["patients"] = [
            {"id": i, "lat": 44.7, "lon": 15.2, "mobility": "walks"} for i in range(1, 52)
        ]

    assert post(many).status_code == 422


def test_empty_patient_list():
    assert post(lambda b: b.update(patients=[])).status_code == 422


def test_unknown_vehicle_type():
    assert post(lambda b: b.update(vehicles=[{"type": "submarine"}])).status_code == 422


def test_empty_vehicle_list():
    assert post(lambda b: b.update(vehicles=[])).status_code == 422


def test_too_many_vehicles():
    assert post(lambda b: b.update(vehicles=[{"type": "kombi"}] * 11)).status_code == 422


def test_old_vehicle_count_field_rejected():
    assert post(lambda b: b.update(vehicle_count=2)).status_code == 422


def test_duplicate_patient_ids():
    def dup(b):
        b["patients"].append(dict(b["patients"][0]))

    assert post(dup).status_code == 422


def test_non_positive_patient_id():
    assert post(lambda b: b["patients"][0].update(id=0)).status_code == 422


def test_unknown_mobility():
    assert post(lambda b: b["patients"][0].update(mobility="flying")).status_code == 422


@pytest.mark.parametrize(
    "mutate",
    [
        lambda b: b["patients"][0].update(lat=50.0),
        lambda b: b["patients"][0].update(lon=10.0),
        lambda b: b["hospital"].update(lat=0.0),
    ],
)
def test_coordinates_outside_sanity_box(mutate):
    assert post(mutate).status_code == 422


def test_unknown_field_rejected():
    assert post(lambda b: b["patients"][0].update(name="x")).status_code == 422


@pytest.mark.parametrize(
    "field,value",
    [
        ("open_hour", 5),
        ("open_hour", 12),
        ("close_hour", 12),
        ("close_hour", 21),
        ("slots_per_hour", 0),
        ("slots_per_hour", 21),
    ],
)
def test_hospital_capacity_bounds_rejected(field, value):
    assert post(lambda b: b["hospital"].update({field: value})).status_code == 422


@pytest.mark.parametrize(
    "field,value",
    [
        ("department", "dermatologija"),
        ("time_window", "evening"),
    ],
)
def test_unknown_department_or_time_window_rejected(field, value):
    assert post(lambda b: b["patients"][0].update({field: value})).status_code == 422


@pytest.mark.parametrize(
    "extra",
    [
        {"takes_others": True, "offered_seats": 2},
        {"own_car": True, "mobility": "wheelchair", "takes_others": True, "offered_seats": 1},
        {"own_car": True, "takes_others": True, "offered_seats": 5},
        {"own_car": True, "offered_seats": 2},
        {"offered_seats": 2},
    ],
)
def test_own_car_invalid_combinations_rejected(extra):
    assert post(lambda b: b["patients"][0].update(extra)).status_code == 422
