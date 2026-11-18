from fastapi.testclient import TestClient

from app import config, main

client = TestClient(main.app)


def test_api_prefix_serves_health():
    assert client.get("/api/health").json() == {"ok": True}


def test_body_too_large_rejected():
    r = client.post("/solve", content=b"x" * (config.MAX_BODY_BYTES + 1), headers={"content-type": "application/json"})
    assert r.status_code == 413


def test_rate_limit(monkeypatch):
    monkeypatch.setattr(config, "SOLVE_RATE_PER_MIN", 2)
    main._hits.clear()
    headers = {"x-forwarded-for": "203.0.113.7"}
    def no_solution(_req):
        raise main.solver.NoSolution()

    monkeypatch.setattr(main.planner, "run", no_solution)
    body = {
        "hospital": {"lat": 44.5435, "lon": 15.36214},
        "vehicles": [{"type": "kombi"}],
        "patients": [{"id": 1, "lat": 44.71, "lon": 15.17, "mobility": "walks"}],
    }
    codes = [client.post("/api/solve", json=body, headers=headers).status_code for _ in range(3)]
    assert codes == [500, 500, 429]
    other = client.post("/api/solve", json=body, headers={"x-forwarded-for": "203.0.113.8"})
    assert other.status_code != 429
    main._hits.clear()
