"""S2 constants. Times are minutes since midnight, local time Europe/Zagreb.
S3 moves some of these into the request."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

ORS_API_KEY = os.environ.get("ORS_API_KEY", "").strip()
ORS_BASE_URL = "https://api.openrouteservice.org"
ORS_PROFILE = "driving-car"
ORS_TIMEOUT_S = 5
ORS_GEOMETRY_BUDGET_S = 5
ORS_MAX_WAYPOINTS = 50
ORS_SNAP_RADIUS_M = 2000
OFFROAD_ASSISTED_MAX_M = 350
OFFROAD_SPEED_KMH = 15
TRAVEL_CACHE_SIZE = 128

# Hosting. All off or generous by default so dev and tests are unaffected.
STATIC_DIR = os.environ.get("STATIC_DIR", "").strip()
SOLVE_RATE_PER_MIN = int(os.environ.get("SOLVE_RATE_PER_MIN", "0"))
MAX_CONCURRENT_SOLVES = int(os.environ.get("MAX_CONCURRENT_SOLVES", "4"))
SOLVE_QUEUE_WAIT_S = 15
MAX_BODY_BYTES = 100_000

MAX_PATIENTS = 50
MAX_VEHICLES = 10
VEHICLE_SEATS = 8


@dataclass(frozen=True)
class VehicleType:
    key: str
    label_hr: str
    seats: int
    wheelchair: int
    stretcher: int


VEHICLE_CATALOGUE: list[VehicleType] = [
    VehicleType(key="kombi", label_hr="Kombi (8 sjedala)", seats=8, wheelchair=0, stretcher=0),
    VehicleType(key="kombi_wc", label_hr="Kombi s rampom (6+1)", seats=6, wheelchair=1, stretcher=0),
    VehicleType(key="sanitet", label_hr="Sanitetsko vozilo", seats=1, wheelchair=0, stretcher=1),
]

VEHICLE_TYPE: dict[str, VehicleType] = {v.key: v for v in VEHICLE_CATALOGUE}


@dataclass(frozen=True)
class Department:
    key: str
    label_hr: str
    duration_min: int


DEPARTMENTS: list[Department] = [
    Department(key="interna", label_hr="Interna medicina", duration_min=30),
    Department(key="kirurgija", label_hr="Kirurgija", duration_min=30),
    Department(key="neurologija", label_hr="Neurologija", duration_min=45),
    Department(key="radiologija", label_hr="Radiologija", duration_min=20),
    Department(key="fizikalna", label_hr="Fizikalna medicina i rehabilitacija", duration_min=60),
    Department(key="dijaliza", label_hr="Dijaliza", duration_min=240),
]

DEPARTMENT: dict[str, Department] = {d.key: d for d in DEPARTMENTS}
DEFAULT_DEPARTMENT = "interna"
NOON_HOUR = 12


DEFAULT_OPEN_HOUR = 7
DEFAULT_CLOSE_HOUR = 15
DEFAULT_SLOTS_PER_HOUR = 8


@dataclass(frozen=True)
class Hours:
    open_s: int
    close_s: int
    vehicle_start_s: int
    vehicle_end_s: int
    slots_per_hour: int

    @classmethod
    def from_hours(
        cls,
        open_hour: int = DEFAULT_OPEN_HOUR,
        close_hour: int = DEFAULT_CLOSE_HOUR,
        slots_per_hour: int = DEFAULT_SLOTS_PER_HOUR,
    ) -> "Hours":
        return cls(
            open_s=open_hour * 3600,
            close_s=close_hour * 3600,
            vehicle_start_s=(open_hour - 1) * 3600,
            vehicle_end_s=close_hour * 3600,
            slots_per_hour=slots_per_hour,
        )


BOARDING_MIN = 5
BOARDING_ALONE_MIN = 10
MAX_RIDE_MIN = 90
SOLVER_TIME_LIMIT_S = 10

DETOUR_FACTOR = 1.3
AVG_SPEED_KMH = 60

# Sanity box around Ličko-senjska županija for all coordinates.
LAT_MIN, LAT_MAX = 43.5, 45.8
LON_MIN, LON_MAX = 14.0, 16.8
