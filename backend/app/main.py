import logging
import threading
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app import config, planner, solver
from app.models import SolveRequest, SolveResponse

log = logging.getLogger("opticare.main")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if not config.ORS_API_KEY:
        log.info("ORS_API_KEY is not set; using straight-line travel estimates")
    yield


app = FastAPI(title="OptiCare sandbox", lifespan=lifespan)


@app.middleware("http")
async def limit_body_size(request: Request, call_next):
    length = request.headers.get("content-length")
    if length is not None and length.isdigit() and int(length) > config.MAX_BODY_BYTES:
        return JSONResponse(status_code=413, content={"detail": "body_too_large"})
    return await call_next(request)


# Per-IP sliding window for /solve. Disabled when SOLVE_RATE_PER_MIN is 0 (dev, tests).
_hits: dict[str, deque[float]] = defaultdict(deque)
_hits_lock = threading.Lock()
# Each solve uses up to SOLVER_TIME_LIMIT_S of one CPU; don't run more at once than the host has.
_solve_slots = threading.BoundedSemaphore(config.MAX_CONCURRENT_SOLVES)


def _client_ip(request: Request) -> str:
    # Behind the host's proxy the visitor's address is the first X-Forwarded-For entry.
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _check_rate(request: Request) -> None:
    limit = config.SOLVE_RATE_PER_MIN
    if limit <= 0:
        return
    now = time.monotonic()
    with _hits_lock:
        q = _hits[_client_ip(request)]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= limit:
            raise HTTPException(status_code=429, detail="rate_limited")
        q.append(now)


api = APIRouter()


@api.get("/health")
def health() -> dict[str, bool]:
    return {"ok": True}


@api.post("/solve", response_model=SolveResponse)
def solve(request: SolveRequest, raw: Request) -> SolveResponse:
    _check_rate(raw)
    if not _solve_slots.acquire(timeout=config.SOLVE_QUEUE_WAIT_S):
        raise HTTPException(status_code=503, detail="busy")
    try:
        return planner.run(request)
    except planner.PlanVerificationFailed:
        raise HTTPException(status_code=500, detail="plan_verification_failed")
    except solver.NoSolution:
        raise HTTPException(status_code=500, detail="no_solution")
    finally:
        _solve_slots.release()


# Dev and tests call /solve; the hosted page calls /api/solve on the same origin.
app.include_router(api)
app.include_router(api, prefix="/api")

# In the hosted image the built frontend is served from the same app (no CORS).
if config.STATIC_DIR and Path(config.STATIC_DIR).is_dir():
    app.mount("/", StaticFiles(directory=config.STATIC_DIR, html=True), name="static")
