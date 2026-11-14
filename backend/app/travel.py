"""Travel-time adapter. The solver and the endpoint only use `TravelProvider`.
S4 adds a road-based implementation (OpenRouteService) behind the same interface."""

import math
from dataclasses import dataclass
from typing import Literal, Protocol

from app import config

Point = tuple[float, float]  # (lat, lon)


@dataclass(frozen=True)
class TravelMatrix:
    durations_s: list[list[int]]
    distances_m: list[list[int]]
    source: Literal["straight_line", "road"]


class TravelProvider(Protocol):
    def matrix(self, points: list[Point]) -> TravelMatrix: ...


def haversine_m(a: Point, b: Point) -> float:
    r = 6_371_000.0
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


class StraightLineTravel:
    """Haversine distance times a detour factor, driven at a constant average speed."""

    def matrix(self, points: list[Point]) -> TravelMatrix:
        speed_ms = config.AVG_SPEED_KMH * 1000 / 3600
        dist: list[list[int]] = []
        dur: list[list[int]] = []
        for a in points:
            drow, trow = [], []
            for b in points:
                d = haversine_m(a, b) * config.DETOUR_FACTOR
                drow.append(round(d))
                trow.append(round(d / speed_ms))
            dist.append(drow)
            dur.append(trow)
        return TravelMatrix(dur, dist, "straight_line")
