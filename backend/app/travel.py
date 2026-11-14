"""Travel-time adapter. The solver and the endpoint only use `TravelProvider`."""

import logging
import math
import threading
from collections import OrderedDict
from dataclasses import dataclass
from typing import Literal, Protocol

import httpx

from app import config

log = logging.getLogger("opticare.travel")

Point = tuple[float, float]  # (lat, lon)


class TravelUnavailable(Exception):
    """Raised when the primary travel-time provider cannot serve a matrix."""


@dataclass(frozen=True)
class TravelMatrix:
    durations_s: list[list[int]]
    distances_m: list[list[int]]
    source: Literal["straight_line", "road"]
    unroutable: frozenset[int] = frozenset()


@dataclass(frozen=True)
class _RawTravelMatrix:
    durations_s: list[list[int | None]]
    distances_m: list[list[int | None]]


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


def _parse_matrix(raw_rows: object, n: int, name: str) -> list[list[int | None]]:
    if not isinstance(raw_rows, list) or len(raw_rows) != n:
        raise TravelUnavailable(f"ORS returned unexpected {name} matrix shape")
    parsed: list[list[int | None]] = []
    for row in raw_rows:
        if not isinstance(row, list) or len(row) != n:
            raise TravelUnavailable(f"ORS returned unexpected {name} row shape")
        parsed_row: list[int | None] = []
        for val in row:
            if val is None:
                parsed_row.append(None)
            elif isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val):
                parsed_row.append(round(val))
            else:
                raise TravelUnavailable(f"ORS returned invalid {name} value")
        parsed.append(parsed_row)
    return parsed


def _collect_unroutable(
    durations: list[list[int | None]],
    distances: list[list[int | None]],
) -> frozenset[int]:
    n = len(durations)
    return frozenset(
        i
        for i in range(1, n)
        if (
            durations[0][i] is None
            or durations[i][0] is None
            or distances[0][i] is None
            or distances[i][0] is None
        )
    )


def _is_finite_number(val: object) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val)


def _parse_directions(data: object) -> list[Point] | None:
    if not isinstance(data, dict):
        return None
    features = data.get("features")
    if not isinstance(features, list) or not features or not isinstance(features[0], dict):
        return None
    geometry = features[0].get("geometry")
    if not isinstance(geometry, dict):
        return None
    coords = geometry.get("coordinates")
    if not isinstance(coords, list) or len(coords) < 2:
        return None
    result: list[Point] = []
    for coord in coords:
        if not isinstance(coord, list) or len(coord) < 2:
            return None
        lon, lat = coord[0], coord[1]
        if not (_is_finite_number(lon) and _is_finite_number(lat)):
            return None
        result.append((round(float(lat), 5), round(float(lon), 5)))
    return result


def _parse_snap(data: object, n: int) -> list[Point | None] | None:
    if not isinstance(data, dict):
        return None
    locations = data.get("locations")
    if not isinstance(locations, list) or len(locations) != n:
        return None
    result: list[Point | None] = []
    for item in locations:
        if item is None:
            result.append(None)
            continue
        if not isinstance(item, dict):
            return None
        loc = item.get("location")
        if not isinstance(loc, list) or len(loc) < 2:
            return None
        lon, lat = loc[0], loc[1]
        if not (_is_finite_number(lon) and _is_finite_number(lat)):
            return None
        result.append((round(float(lat), 5), round(float(lon), 5)))
    return result


class OrsTravel:
    """OpenRouteService matrix and directions provider with in-memory LRU caches."""

    def __init__(
        self,
        api_key: str,
        base_url: str = config.ORS_BASE_URL,
        profile: str = config.ORS_PROFILE,
        timeout_s: float = config.ORS_TIMEOUT_S,
        cache_size: int = config.TRAVEL_CACHE_SIZE,
        client: httpx.Client | None = None,
    ) -> None:
        self._api_key = api_key.strip()
        self._base_url = base_url.rstrip("/")
        self._profile = profile
        self._timeout_s = timeout_s
        self._cache_size = cache_size
        self._client = client
        self._lock = threading.Lock()
        self._cache: OrderedDict[tuple[Point, ...], _RawTravelMatrix] = OrderedDict()
        self._geom_cache: OrderedDict[tuple[Point, ...], list[Point]] = OrderedDict()

    def raw_matrix(self, points: list[Point]) -> _RawTravelMatrix:
        if not self._api_key:
            raise TravelUnavailable("missing ORS API key")
        n = len(points)
        if n == 0:
            return _RawTravelMatrix([], [])

        cache_key = tuple((round(lat, 5), round(lon, 5)) for lat, lon in points)
        with self._lock:
            cached = self._cache.get(cache_key)
            if cached is not None:
                self._cache.move_to_end(cache_key)
                return cached

        url = f"{self._base_url}/v2/matrix/{self._profile}"
        payload = {
            "locations": [[lon, lat] for lat, lon in points],
            "metrics": ["duration", "distance"],
            "units": "m",
        }
        headers = {"Authorization": self._api_key}

        try:
            if self._client is not None:
                resp = self._client.post(url, json=payload, headers=headers, timeout=self._timeout_s)
            else:
                with httpx.Client(timeout=self._timeout_s) as client:
                    resp = client.post(url, json=payload, headers=headers)
        except httpx.TimeoutException as exc:
            raise TravelUnavailable("ORS request timed out") from exc
        except httpx.HTTPError as exc:
            raise TravelUnavailable(f"ORS request failed: {type(exc).__name__}") from exc

        if resp.status_code < 200 or resp.status_code >= 300:
            raise TravelUnavailable(f"ORS returned HTTP {resp.status_code}")

        try:
            data = resp.json()
        except ValueError as exc:
            raise TravelUnavailable("ORS returned invalid JSON") from exc

        if not isinstance(data, dict):
            raise TravelUnavailable("ORS response is not a JSON object")

        durations = _parse_matrix(data.get("durations"), n, "durations")
        distances = _parse_matrix(data.get("distances"), n, "distances")

        if (
            durations[0][0] is None
            or distances[0][0] is None
            or (
                n > 1
                and all(
                    durations[0][i] is None
                    or durations[i][0] is None
                    or distances[0][i] is None
                    or distances[i][0] is None
                    for i in range(1, n)
                )
            )
        ):
            raise TravelUnavailable("hospital location is not routable")

        result = _RawTravelMatrix(durations, distances)
        if self._cache_size > 0:
            with self._lock:
                self._cache[cache_key] = result
                self._cache.move_to_end(cache_key)
                while len(self._cache) > self._cache_size:
                    self._cache.popitem(last=False)
        return result

    def matrix(self, points: list[Point]) -> TravelMatrix:
        raw = self.raw_matrix(points)
        unroutable = _collect_unroutable(raw.durations_s, raw.distances_m)
        dur = [[0 if v is None else v for v in row] for row in raw.durations_s]
        dist = [[0 if v is None else v for v in row] for row in raw.distances_m]
        return TravelMatrix(dur, dist, "road", unroutable=unroutable)

    def route_geometry(self, points: list[Point], timeout_s: float | None = None) -> list[Point] | None:
        """Fetch road geometry for an ordered list of (lat, lon) waypoints."""
        if not self._api_key:
            return None

        waypoints: list[Point] = []
        for lat, lon in points:
            pt = (round(lat, 5), round(lon, 5))
            if not waypoints or waypoints[-1] != pt:
                waypoints.append(pt)
        if len(waypoints) < 2 or len(waypoints) > config.ORS_MAX_WAYPOINTS:
            return None

        cache_key = tuple(waypoints)
        with self._lock:
            cached = self._geom_cache.get(cache_key)
            if cached is not None:
                self._geom_cache.move_to_end(cache_key)
                return list(cached)

        timeout = self._timeout_s if timeout_s is None else timeout_s
        if timeout <= 0:
            return None

        url = f"{self._base_url}/v2/directions/{self._profile}/geojson"
        payload = {"coordinates": [[lon, lat] for lat, lon in waypoints]}
        headers = {"Authorization": self._api_key}

        try:
            if self._client is not None:
                resp = self._client.post(url, json=payload, headers=headers, timeout=timeout)
            else:
                with httpx.Client(timeout=timeout) as client:
                    resp = client.post(url, json=payload, headers=headers)
        except httpx.TimeoutException:
            log.warning("ORS directions request timed out")
            return None
        except httpx.HTTPError as exc:
            log.warning("ORS directions request failed: %s", type(exc).__name__)
            return None

        if resp.status_code < 200 or resp.status_code >= 300:
            log.warning("ORS directions returned HTTP %d", resp.status_code)
            return None

        try:
            data = resp.json()
        except ValueError:
            log.warning("ORS directions returned invalid JSON")
            return None

        result = _parse_directions(data)
        if result is None:
            log.warning("ORS directions returned malformed body")
            return None

        if self._cache_size > 0:
            with self._lock:
                self._geom_cache[cache_key] = result
                self._geom_cache.move_to_end(cache_key)
                while len(self._geom_cache) > self._cache_size:
                    self._geom_cache.popitem(last=False)
        return list(result)

    def snap(
        self, points: list[Point], radius_m: int = config.ORS_SNAP_RADIUS_M
    ) -> list[Point | None]:
        """Snap off-road (lat, lon) points to the nearest road within `radius_m`."""
        if not points:
            return []
        if not self._api_key:
            return [None] * len(points)

        url = f"{self._base_url}/v2/snap/{self._profile}"
        payload = {
            "locations": [[lon, lat] for lat, lon in points],
            "radius": radius_m,
        }
        headers = {"Authorization": self._api_key}

        try:
            if self._client is not None:
                resp = self._client.post(url, json=payload, headers=headers, timeout=self._timeout_s)
            else:
                with httpx.Client(timeout=self._timeout_s) as client:
                    resp = client.post(url, json=payload, headers=headers)
        except httpx.TimeoutException:
            log.warning("ORS snap request timed out")
            return [None] * len(points)
        except httpx.HTTPError as exc:
            log.warning("ORS snap request failed: %s", type(exc).__name__)
            return [None] * len(points)

        if resp.status_code < 200 or resp.status_code >= 300:
            log.warning("ORS snap returned HTTP %d", resp.status_code)
            return [None] * len(points)

        try:
            data = resp.json()
        except ValueError:
            log.warning("ORS snap returned invalid JSON")
            return [None] * len(points)

        parsed = _parse_snap(data, len(points))
        if parsed is None:
            log.warning("ORS snap returned malformed body")
            return [None] * len(points)
        return parsed


class FallbackTravel:
    """Tries a primary TravelProvider and falls back to straight-line on failure or unroutable cells."""

    def __init__(self, primary: TravelProvider, fallback: TravelProvider) -> None:
        self._primary = primary
        self._fallback = fallback

    def route_geometry(self, points: list[Point], timeout_s: float | None = None) -> list[Point] | None:
        fn = getattr(self._primary, "route_geometry", None)
        if fn is None:
            return None
        return fn(points, timeout_s=timeout_s)

    def snap(
        self, points: list[Point], radius_m: int = config.ORS_SNAP_RADIUS_M
    ) -> list[Point | None]:
        fn = getattr(self._primary, "snap", None)
        if fn is None:
            return [None] * len(points)
        return fn(points, radius_m=radius_m)

    def matrix(self, points: list[Point]) -> TravelMatrix:
        try:
            if isinstance(self._primary, OrsTravel):
                raw = self._primary.raw_matrix(points)
                return self._resolve_raw(points, raw)
            return self._primary.matrix(points)
        except TravelUnavailable as exc:
            log.warning("road travel matrix unavailable (%s); falling back to straight-line", exc)
            return self._fallback.matrix(points)

    def _resolve_raw(self, points: list[Point], raw: _RawTravelMatrix) -> TravelMatrix:
        unroutable = _collect_unroutable(raw.durations_s, raw.distances_m)
        has_none = any(v is None for row in raw.durations_s for v in row) or any(
            v is None for row in raw.distances_m for v in row
        )
        if not has_none:
            dur = [[v for v in row if v is not None] for row in raw.durations_s]
            dist = [[v for v in row if v is not None] for row in raw.distances_m]
            return TravelMatrix(dur, dist, "road", unroutable=unroutable)

        fb = self._fallback.matrix(points)
        n = len(points)
        dur = [
            [
                fb.durations_s[i][j] if raw.durations_s[i][j] is None else raw.durations_s[i][j]
                for j in range(n)
            ]
            for i in range(n)
        ]
        dist = [
            [
                fb.distances_m[i][j] if raw.distances_m[i][j] is None else raw.distances_m[i][j]
                for j in range(n)
            ]
            for i in range(n)
        ]
        return TravelMatrix(dur, dist, "road", unroutable=unroutable)
