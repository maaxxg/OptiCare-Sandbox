import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from app import config, planner, solver
from app.models import SolveRequest, SolveResponse

log = logging.getLogger("opticare.main")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if not config.ORS_API_KEY:
        log.info("ORS_API_KEY is not set; using straight-line travel estimates")
    yield


app = FastAPI(title="OptiCare sandbox", lifespan=lifespan)


@app.get("/health")
def health() -> dict[str, bool]:
    return {"ok": True}


@app.post("/solve", response_model=SolveResponse)
def solve(request: SolveRequest) -> SolveResponse:
    try:
        return planner.run(request)
    except planner.PlanVerificationFailed:
        raise HTTPException(status_code=500, detail="plan_verification_failed")
    except solver.NoSolution:
        raise HTTPException(status_code=500, detail="no_solution")
