"""Routing via OSRM (alternatives) with a via-waypoint fallback so the app can almost always offer three routes."""
import bisect
import math
from dataclasses import dataclass

import requests

from . import config
from .cache import TTLCache
from .geo import cumulative_miles

M_PER_MI = 1609.344
_cache = TTLCache(ttl_seconds=3600, max_items=200)


class RoutingError(Exception):
    pass


@dataclass
class RouteOption:
    coords: list           # GeoJSON [lon, lat] vertices
    cum: list              # cumulative miles per vertex
    distance_mi: float
    duration_s: float      # already adjusted for trucks
    profile_mi: list       # cumulative miles at each maneuver
    profile_s: list        # cumulative seconds at each maneuver
    via: str
    source: str            # 'osrm-alternative' | 'via-waypoint'

    def seconds_at(self, mile):
        """Driving time from the origin to `mile`, interpolated between OSRM maneuver boundaries."""
        pm, ps = self.profile_mi, self.profile_s
        i = bisect.bisect_right(pm, mile)
        if i <= 0:
            return 0.0
        if i >= len(pm):
            return ps[-1]
        span = pm[i] - pm[i - 1]
        f = (mile - pm[i - 1]) / span if span > 0 else 0.0
        return ps[i - 1] + f * (ps[i] - ps[i - 1])


def _osrm(points, alternatives):
    path = ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in points)
    params = {
        "alternatives": str(alternatives) if alternatives else "false",
        "overview": "full",
        "geometries": "geojson",
        "steps": "true",
    }
    try:
        resp = requests.get(
            f"{config.OSRM_URL}/route/v1/driving/{path}",
            params=params,
            timeout=config.HTTP_TIMEOUT,
            headers={"User-Agent": config.USER_AGENT},
        )
    except requests.RequestException as exc:
        raise RoutingError("The routing service could not be reached. Please try again shortly.") from exc
    try:
        data = resp.json()
    except ValueError as exc:
        raise RoutingError(f"Routing service returned an unreadable response (HTTP {resp.status_code}).") from exc
    code = data.get("code")
    if code == "NoRoute":
        raise RoutingError("No drivable route exists between those two places.")
    if code != "Ok":
        raise RoutingError(data.get("message") or f"Routing service error ({code or resp.status_code}).")
    return data["routes"]


def _via_label(route):
    """'I 35 · I 40' style summary from the roads that carry most of the distance."""
    totals, order = {}, []
    for leg in route.get("legs", []):
        for step in leg.get("steps", []):
            label = (step.get("ref") or step.get("name") or "").split(";")[0].strip()
            if not label:
                continue
            if label not in totals:
                order.append(label)
                totals[label] = 0.0
            totals[label] += step.get("distance", 0.0)
    total = sum(totals.values()) or 1.0
    top = sorted(totals, key=totals.get, reverse=True)[:3]
    top = [r for r in top if totals[r] / total >= 0.08]
    top.sort(key=order.index)
    return " · ".join(top) if top else "local roads"


def _build_option(route, source):
    coords = route["geometry"]["coordinates"]
    if len(coords) < 2:
        raise RoutingError("Routing service returned an empty geometry.")
    distance_mi = route["distance"] / M_PER_MI
    cum = cumulative_miles(coords, distance_mi)
    factor = config.TRUCK_TIME_FACTOR
    pm, ps = [0.0], [0.0]
    for leg in route.get("legs", []):
        for step in leg.get("steps", []):
            pm.append(pm[-1] + step["distance"] / M_PER_MI)
            ps.append(ps[-1] + step["duration"] * factor)
    if len(pm) < 2:  # no steps: fall back to a straight-line time profile
        pm, ps = [0.0, distance_mi], [0.0, route["duration"] * factor]
    return RouteOption(coords, cum, distance_mi, route["duration"] * factor, pm, ps, _via_label(route), source)


def _cells(option, size=0.02):
    return {(round(lat / size), round(lon / size)) for lon, lat in option.coords}


def _similarity(a_cells, b_cells):
    union = len(a_cells | b_cells)
    return len(a_cells & b_cells) / union if union else 1.0


def _via_candidates(origin, destination):
    (lat1, lon1), (lat2, lon2) = origin, destination
    mlat, mlon = (lat1 + lat2) / 2, (lon1 + lon2) / 2
    kx = math.cos(math.radians(mlat)) or 1e-6
    dlat, dlon = lat2 - lat1, (lon2 - lon1) * kx
    length = math.hypot(dlat, dlon)
    if length < 1e-3:
        return
    p_lat, p_lon = -dlon / length, dlat / length
    for k in (0.16, -0.16, 0.3, -0.3):
        yield mlat + p_lat * length * k, mlon + (p_lon * length * k) / kx


def fetch_routes(origin, destination):
    """Returns (routes, warnings). `origin`/`destination` are (lat, lon). Up to three distinct routes."""
    key = (round(origin[0], 3), round(origin[1], 3), round(destination[0], 3), round(destination[1], 3))
    cached = _cache.get(key)
    if cached:
        return cached

    warnings = []
    options = [_build_option(r, "osrm-alternative") for r in _osrm([origin, destination], 3)]

    if len(options) < 3:
        shortest = min(o.distance_mi for o in options)
        seen = [_cells(o) for o in options]
        for via in _via_candidates(origin, destination):
            if len(options) >= 3:
                break
            try:
                routes = _osrm([origin, via, destination], 0)
            except RoutingError:
                continue
            candidate = _build_option(routes[0], "via-waypoint")
            if candidate.distance_mi > shortest * 1.7:
                continue
            cells = _cells(candidate)
            if any(_similarity(cells, s) > 0.8 for s in seen):
                continue
            options.append(candidate)
            seen.append(cells)

    if len(options) < 3:
        warnings.append(
            f"The routing provider found only {len(options)} meaningfully different route(s) for this trip."
        )
    result = (options[:3], warnings)
    _cache.set(key, result)
    return result
