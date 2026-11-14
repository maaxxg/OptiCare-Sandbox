import pytest

from app import config, planner


@pytest.fixture(autouse=True)
def fast_solver(monkeypatch):
    monkeypatch.setattr(config, "SOLVER_TIME_LIMIT_S", 1)


@pytest.fixture(autouse=True)
def no_ors_key(monkeypatch):
    monkeypatch.setattr(config, "ORS_API_KEY", "")
    monkeypatch.delenv("ORS_API_KEY", raising=False)
    monkeypatch.setattr(planner, "_ors_travel", None)
    monkeypatch.setattr(planner, "_ors_key", "")
