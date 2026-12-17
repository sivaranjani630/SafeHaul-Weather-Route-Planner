"""Geometry helpers: distances along a route, checkpoint sampling, polyline thinning."""
import bisect
import math

EARTH_RADIUS_MI = 3958.7613


def haversine_mi(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = p2 - p1
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * EARTH_RADIUS_MI * math.asin(min(1.0, math.sqrt(a)))


def cumulative_miles(coords, total_miles=None):
    """coords are GeoJSON [lon, lat]. Returns cumulative miles per vertex.

    If total_miles is given the profile is rescaled so it matches the routing engine's own distance exactly.
    """
    cum = [0.0]
    for (lo1, la1), (lo2, la2) in zip(coords, coords[1:]):
        cum.append(cum[-1] + haversine_mi(la1, lo1, la2, lo2))
    if total_miles and cum[-1] > 0:
        k = total_miles / cum[-1]
        cum = [c * k for c in cum]
    return cum


def point_at_mile(coords, cum, mile):
    """Return (lat, lon) located `mile` miles along the polyline."""
    if mile <= 0:
        return coords[0][1], coords[0][0]
    if mile >= cum[-1]:
        return coords[-1][1], coords[-1][0]
    i = bisect.bisect_right(cum, mile)
    span = cum[i] - cum[i - 1]
    f = (mile - cum[i - 1]) / span if span > 0 else 0.0
    lon = coords[i - 1][0] + f * (coords[i][0] - coords[i - 1][0])
    lat = coords[i - 1][1] + f * (coords[i][1] - coords[i - 1][1])
    return lat, lon


def checkpoint_miles(total, interval):
    """Mile markers 0, I, 2I ... plus the destination (unless it is within a mile of the last marker)."""
    positions, m = [], 0.0
    while m < total - 1e-6:
        positions.append(round(m, 3))
        m += interval
    if not positions or total - positions[-1] > 1.0:
        positions.append(round(total, 3))
    return positions


def stretches(positions, total):
    """The slice of road each checkpoint represents (half-way to its neighbours). They tile [0, total] exactly."""
    out = []
    last = len(positions) - 1
    for i, p in enumerate(positions):
        lo = 0.0 if i == 0 else (positions[i - 1] + p) / 2
        hi = total if i == last else (p + positions[i + 1]) / 2
        out.append((lo, hi))
    return out


def downsample(coords, cum, max_points=900):
    """Thin a dense polyline for the browser. Returns ([[lat, lon], ...], cumulative miles per kept vertex)."""
    n = len(coords)
    if n <= max_points:
        idx = list(range(n))
    else:
        step = (n - 1) / (max_points - 1)
        idx = sorted({round(i * step) for i in range(max_points)} | {n - 1})
    return [[round(coords[i][1], 5), round(coords[i][0], 5)] for i in idx], [cum[i] for i in idx]


def segment_indices(geom_cum, lo, hi):
    """Index range [i0, i1] of the thinned polyline covering the mile range [lo, hi]."""
    last = len(geom_cum) - 1
    i0 = max(0, bisect.bisect_right(geom_cum, lo) - 1)
    i1 = min(last, bisect.bisect_left(geom_cum, hi))
    if i1 <= i0:
        i1 = min(i0 + 1, last)
    return i0, i1
