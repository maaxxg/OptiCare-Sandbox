"""S2 constants. Times are minutes since midnight, local time Europe/Zagreb.
S3 moves some of these into the request."""

MAX_PATIENTS = 50
MAX_VEHICLES = 10
VEHICLE_SEATS = 8

HOSPITAL_OPEN = 7 * 60
HOSPITAL_CLOSE = 15 * 60
VEHICLE_START = 6 * 60
VEHICLE_END = 15 * 60

BOARDING_MIN = 5
MAX_RIDE_MIN = 90
SOLVER_TIME_LIMIT_S = 5

DETOUR_FACTOR = 1.3
AVG_SPEED_KMH = 60

# Sanity box around Ličko-senjska županija for all coordinates.
LAT_MIN, LAT_MAX = 43.5, 45.8
LON_MIN, LON_MAX = 14.0, 16.8
