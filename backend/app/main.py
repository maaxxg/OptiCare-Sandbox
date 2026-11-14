from fastapi import FastAPI, HTTPException

from app import planner, solver
from app.models import SolveRequest, SolveResponse

app = FastAPI(title="OptiCare sandbox")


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
