"""S2 constants. Times are minutes since midnight, local time Europe/Zagreb.
S3 moves some of these into the request."""

from dataclasses import dataclass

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


HOSPITAL_OPEN = 7 * 60
HOSPITAL_CLOSE = 15 * 60
VEHICLE_START = 6 * 60
VEHICLE_END = 15 * 60

BOARDING_MIN = 5
MAX_RIDE_MIN = 90
SOLVER_TIME_LIMIT_S = 5
HOSPITAL_SLOTS_PER_HOUR = 8

DETOUR_FACTOR = 1.3
AVG_SPEED_KMH = 60

# Sanity box around Ličko-senjska županija for all coordinates.
LAT_MIN, LAT_MAX = 43.5, 45.8
LON_MIN, LON_MAX = 14.0, 16.8
