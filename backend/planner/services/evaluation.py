"""Evaluate a route's checkpoints against the forecast for a given departure offset and load."""
from dataclasses import dataclass
from datetime import timedelta

from . import risk, weather


@dataclass
class Context:
    departure: object        # aware datetime (UTC)
    base_hour: object        # departure floored to the hour; index 0 of every weather series
    series_map: dict         # {(lat, lon): Series | None}
    basis: str               # 'sustained' | 'gust'


def build_checkpoints(option, positions, stretch_ranges):
    from .geo import point_at_mile

    cps = []
    for i, (mile, (lo, hi)) in enumerate(zip(positions, stretch_ranges)):
        lat, lon = point_at_mile(option.coords, option.cum, mile)
        cps.append({
            "i": i, "mile": mile, "lat": lat, "lon": lon, "lo": lo, "hi": hi, "miles": hi - lo,
            "t_s": option.seconds_at(mile), "key": weather.snap(lat, lon),
        })
    return cps


def evaluate_route(cps, ctx, offset_h, load_lb):
    """Weather is looked up at the truck's estimated arrival time at every checkpoint."""
    rows = []
    for cp in cps:
        eta = ctx.departure + timedelta(hours=offset_h, seconds=cp["t_s"])
        idx = round((eta - ctx.base_hour).total_seconds() / 3600)
        sample = weather.sample(ctx.series_map.get(cp["key"]), idx, ctx.basis)
        rows.append({"eta": eta, "idx": idx, "sample": sample, "risk": risk.classify_sample(sample, load_lb)})
    return rows


def metrics_for(cps, rows, duration_s):
    miles = [cp["miles"] for cp in cps]
    levels = [r["risk"].level if r["risk"] else None for r in rows]
    baseline = [risk.classify_sample(r["sample"], 0).level if r["sample"] else None for r in rows]
    m = risk.route_metrics(miles, levels, baseline)
    m["duration_s"] = duration_s
    m["key"] = risk.rank_key(m, duration_s)
    return m


def compact(m):
    return {
        "severe_miles": round(m["severe_miles"], 1),
        "high_miles": round(m["high_miles"], 1),
        "no_travel_miles": round(m["no_travel_miles"], 1),
        "avg_risk": None if m["avg_risk"] is None else round(m["avg_risk"], 2),
        "coverage_pct": round(m["coverage"] * 100),
        "duration_min": round(m["duration_s"] / 60),
    }
