import pytest

from app import config


@pytest.fixture(autouse=True)
def fast_solver(monkeypatch):
    monkeypatch.setattr(config, "SOLVER_TIME_LIMIT_S", 1)
