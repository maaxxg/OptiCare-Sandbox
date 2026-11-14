import json

import httpx
import pytest

from app import config, planner
from app.models import HospitalIn, PatientIn, SolveRequest, VehicleIn
from app.travel import FallbackTravel, OrsTravel, StraightLineTravel, TravelMatrix


def _make_client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_ors_happy_path():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["auth"] = request.headers.get("Authorization")
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "durations": [[0.0, 610.4, 920.6], [610.4, 0.0, 305.2], [920.6, 305.2, 0.0]],
                "distances": [[0.0, 10000.4, 15000.8], [10000.4, 0.0, 5000.1], [15000.8, 5000.1, 0.0]],
            },
        )

    ors = OrsTravel(api_key="test-secret-key", client=_make_client(handler))
    pts = [(44.5435, 15.36214), (44.71, 15.17), (44.62, 15.5)]
    tm = ors.matrix(pts)

    assert captured["url"].endswith("/v2/matrix/driving-car")
    assert captured["auth"] == "test-secret-key"
    assert captured["body"]["locations"] == [[15.36214, 44.5435], [15.17, 44.71], [15.5, 44.62]]
    assert captured["body"]["metrics"] == ["duration", "distance"]
    assert captured["body"]["units"] == "m"

    assert tm.source == "road"
    assert tm.unroutable == frozenset()
    assert tm.durations_s == [[0, 610, 921], [610, 0, 305], [921, 305, 0]]
    assert tm.distances_m == [[0, 10000, 15001], [10000, 0, 5000], [15001, 5000, 0]]
    assert all(isinstance(v, int) for row in tm.durations_s for v in row)
    assert all(isinstance(v, int) for row in tm.distances_m for v in row)


@pytest.mark.parametrize(
    "handler",
    [
        lambda req: httpx.Response(500, json={"error": "server error"}),
        lambda req: httpx.Response(429, json={"error": "rate limit"}),
        lambda req: (_ for _ in ()).throw(httpx.ReadTimeout("timed out", request=req)),
        lambda req: httpx.Response(200, content=b"not-json"),
        lambda req: httpx.Response(200, json={"durations": [[0]], "distances": [[0]]}),  # wrong shape
        lambda req: httpx.Response(
            200,
            json={
                "durations": [[0, None], [600, 0]],
                "distances": [[0, 10000], [10000, 0]],
            },
        ),  # null for hospital
    ],
    ids=["http_500", "http_429", "timeout", "malformed_json", "wrong_shape", "hospital_null"],
)
def test_fallback_to_straight_line_on_ors_failure(handler, caplog):
    ors = OrsTravel(api_key="test-secret-key", client=_make_client(handler))
    fb = FallbackTravel(ors, StraightLineTravel())
    pts = [(44.5435, 15.36214), (44.71, 15.17)]
    with caplog.at_level("WARNING"):
        tm = fb.matrix(pts)

    assert tm.source == "straight_line"
    assert tm.unroutable == frozenset()
    assert "test-secret-key" not in caplog.text


def test_no_key_uses_straight_line(monkeypatch):
    monkeypatch.setattr(config, "ORS_API_KEY", "")
    provider = planner.get_travel()
    assert isinstance(provider, StraightLineTravel)
    tm = provider.matrix([(44.5435, 15.36214), (44.71, 15.17)])
    assert tm.source == "straight_line"


def test_patient_null_becomes_no_road_and_others_are_planned():
    # Index 0: hospital, Index 1: patient 1 (routable), Index 2: patient 2 (null -> unroutable)
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "durations": [
                    [0, 600, None],
                    [600, 0, None],
                    [None, None, 0],
                ],
                "distances": [
                    [0, 10000, None],
                    [10000, 0, None],
                    [None, None, 0],
                ],
            },
        )

    fb = FallbackTravel(OrsTravel(api_key="k", client=_make_client(handler)), StraightLineTravel())
    req = SolveRequest(
        hospital=HospitalIn(lat=44.5435, lon=15.36214),
        vehicles=[VehicleIn(type="kombi")],
        patients=[
            PatientIn(id=1, lat=44.71, lon=15.17, mobility="walks"),
            PatientIn(id=2, lat=44.62, lon=15.5, mobility="walks"),
        ],
    )
    resp = planner.run(req, travel=fb)
    assert resp.travel_time_source == "road"
    assert [s.patient_id for s in resp.served] == [1]
    assert [(u.patient_id, u.reason) for u in resp.unserved] == [(2, "no_road")]


def test_cache_hits_on_identical_points_and_never_caches_failure():
    calls = 0
    should_fail = True

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if should_fail:
            return httpx.Response(500)
        return httpx.Response(
            200,
            json={
                "durations": [[0, 600], [600, 0]],
                "distances": [[0, 10000], [10000, 0]],
            },
        )

    ors = OrsTravel(api_key="k", client=_make_client(handler))
    fb = FallbackTravel(ors, StraightLineTravel())
    pts = [(44.5435, 15.36214), (44.71, 15.17)]

    # Failure is not cached.
    tm1 = fb.matrix(pts)
    assert tm1.source == "straight_line"
    assert calls == 1

    # Now ORS succeeds -> called once, then cached on second call.
    should_fail = False
    tm2 = fb.matrix(pts)
    tm3 = fb.matrix(pts)
    assert tm2.source == "road"
    assert tm3.source == "road"
    assert calls == 2


def test_planner_run_with_fake_road_provider():
    class FakeRoadTravel:
        def matrix(self, points):
            n = len(points)
            dur = [[0 if i == j else 600 for j in range(n)] for i in range(n)]
            dist = [[0 if i == j else 10000 for j in range(n)] for i in range(n)]
            return TravelMatrix(dur, dist, "road")

    req = SolveRequest(
        hospital=HospitalIn(lat=44.5435, lon=15.36214),
        vehicles=[VehicleIn(type="kombi")],
        patients=[
            PatientIn(id=1, lat=44.71, lon=15.17, mobility="walks"),
            PatientIn(id=2, lat=44.62, lon=15.5, mobility="cane"),
        ],
    )
    resp = planner.run(req, travel=FakeRoadTravel())
    assert resp.travel_time_source == "road"
    assert sorted(s.patient_id for s in resp.served) == [1, 2]
    assert resp.unserved == []


def test_route_geometry_happy_path_and_cache():
    captured = {}
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        captured["url"] = str(request.url)
        captured["auth"] = request.headers.get("Authorization")
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "features": [
                    {
                        "geometry": {
                            "type": "LineString",
                            "coordinates": [
                                [15.36214123, 44.54350123],
                                [15.25123456, 44.62345678],
                                [15.170001, 44.710004],
                            ],
                        }
                    }
                ]
            },
        )

    ors = OrsTravel(api_key="test-secret-key", client=_make_client(handler))
    pts = [(44.54350123, 15.36214123), (44.710004, 15.170001)]
    geom1 = ors.route_geometry(pts)
    geom2 = ors.route_geometry(pts)

    assert captured["url"].endswith("/v2/directions/driving-car/geojson")
    assert captured["auth"] == "test-secret-key"
    assert captured["body"] == {"coordinates": [[15.36214, 44.5435], [15.17, 44.71]]}
    assert geom1 == [(44.5435, 15.36214), (44.62346, 15.25123), (44.71, 15.17)]
    assert geom2 == geom1
    assert calls == 1


@pytest.mark.parametrize(
    "handler",
    [
        lambda req: httpx.Response(500, json={"error": "server error"}),
        lambda req: (_ for _ in ()).throw(httpx.ReadTimeout("timed out", request=req)),
        lambda req: httpx.Response(200, content=b"not-json"),
        lambda req: httpx.Response(200, json={"features": []}),
    ],
    ids=["http_500", "timeout", "malformed_json", "empty_features"],
)
def test_route_geometry_failure_returns_none_and_hides_key(handler, caplog):
    ors = OrsTravel(api_key="test-secret-key", client=_make_client(handler))
    pts = [(44.5435, 15.36214), (44.71, 15.17)]
    with caplog.at_level("WARNING"):
        geom = ors.route_geometry(pts)

    assert geom is None
    assert caplog.records
    assert "test-secret-key" not in caplog.text


def test_route_geometry_drops_consecutive_duplicates():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={"features": [{"geometry": {"coordinates": [[15.36214, 44.5435], [15.17, 44.71]]}}]},
        )

    ors = OrsTravel(api_key="k", client=_make_client(handler))
    pts = [
        (44.5435, 15.36214),
        (44.5435, 15.36214),
        (44.71, 15.17),
        (44.5435, 15.36214),
        (44.5435, 15.36214),
    ]
    geom = ors.route_geometry(pts)
    assert geom == [(44.5435, 15.36214), (44.71, 15.17)]
    assert captured["body"]["coordinates"] == [
        [15.36214, 44.5435],
        [15.17, 44.71],
        [15.36214, 44.5435],
    ]


def test_route_geometry_skips_when_fewer_than_2_or_more_than_50_waypoints():
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json={})

    ors = OrsTravel(api_key="k", client=_make_client(handler))
    assert ors.route_geometry([(44.5435, 15.36214), (44.5435, 15.36214)]) is None
    too_many = [(44.5 + i * 0.001, 15.3) for i in range(51)]
    assert ors.route_geometry(too_many) is None
    assert calls == 0


def test_planner_with_failing_geometry_still_returns_valid_plan():
    class FakeRoadWithFailingGeom:
        def matrix(self, points):
            n = len(points)
            dur = [[0 if i == j else 600 for j in range(n)] for i in range(n)]
            dist = [[0 if i == j else 10000 for j in range(n)] for i in range(n)]
            return TravelMatrix(dur, dist, "road")

        def route_geometry(self, points, timeout_s=None):
            return None

    req = SolveRequest(
        hospital=HospitalIn(lat=44.5435, lon=15.36214),
        vehicles=[VehicleIn(type="kombi")],
        patients=[PatientIn(id=1, lat=44.71, lon=15.17, mobility="walks")],
    )
    resp = planner.run(req, travel=FakeRoadWithFailingGeom())
    assert resp.travel_time_source == "road"
    assert [s.patient_id for s in resp.served] == [1]
    assert len(resp.routes) == 1
    assert resp.routes[0].geometry is None


def test_planner_with_straight_line_never_calls_geometry():
    class SpyStraightLine(StraightLineTravel):
        def __init__(self):
            self.geom_called = False

        def route_geometry(self, points, timeout_s=None):
            self.geom_called = True
            return [(44.5, 15.3), (44.7, 15.1)]

    spy = SpyStraightLine()
    req = SolveRequest(
        hospital=HospitalIn(lat=44.5435, lon=15.36214),
        vehicles=[VehicleIn(type="kombi")],
        patients=[PatientIn(id=1, lat=44.71, lon=15.17, mobility="walks")],
    )
    resp = planner.run(req, travel=spy)
    assert resp.travel_time_source == "straight_line"
    assert spy.geom_called is False
    assert resp.routes[0].geometry is None


def test_snap_happy_path():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["auth"] = request.headers.get("Authorization")
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "locations": [
                    {"location": [15.171234, 44.712345], "snapped_distance": 120.5},
                    None,
                ]
            },
        )

    ors = OrsTravel(api_key="test-secret-key", client=_make_client(handler))
    res = ors.snap([(44.71, 15.17), (44.62, 15.5)])

    assert captured["url"].endswith("/v2/snap/driving-car")
    assert captured["auth"] == "test-secret-key"
    assert captured["body"] == {
        "locations": [[15.17, 44.71], [15.5, 44.62]],
        "radius": config.ORS_SNAP_RADIUS_M,
    }
    assert res == [(round(44.712345, 5), round(15.171234, 5)), None]


@pytest.mark.parametrize(
    "handler",
    [
        lambda req: httpx.Response(500, json={"error": "server error"}),
        lambda req: (_ for _ in ()).throw(httpx.ReadTimeout("timed out", request=req)),
        lambda req: httpx.Response(200, content=b"not-json"),
        lambda req: httpx.Response(200, json={"locations": [{"location": [15.17, 44.71]}]}),
    ],
    ids=["http_500", "timeout", "malformed_json", "wrong_length"],
)
def test_snap_failure_returns_nones_without_leaking_key(handler, caplog):
    ors = OrsTravel(api_key="test-secret-key", client=_make_client(handler))
    with caplog.at_level("WARNING"):
        res = ors.snap([(44.71, 15.17), (44.62, 15.5)])

    assert res == [None, None]
    assert "test-secret-key" not in caplog.text
