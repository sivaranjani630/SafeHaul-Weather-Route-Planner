"""Orchestrates one trip plan: routes -> checkpoints -> forecast at ETA -> risk -> ranking -> insights."""
import math
from datetime import timezone

from . import config, geo, insights, risk, routing, weather
from .advisor import build_advisor
from .evaluation import Context, build_checkpoints, compact, evaluate_route, metrics_for

LOAD_BANDS = [("Up to 30,000 lb", 30_000), ("30,001 to 40,000 lb", 40_000), ("Over 40,000 lb", 45_000)]


class PlanError(Exception):
    pass


def _iso(dt):
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _round(v, n):
    return None if v is None else round(v, n)


def _hourly(cp, ctx, load_lb):
    """Per-checkpoint risk for forecast hours 0..48 after the (hour-floored) departure: powers the heatmap slider."""
    levels, wind, rain, snow = [], [], [], []
    series = ctx.series_map.get(cp["key"])
    for h in range(config.HEATMAP_HOURS + 1):
        s = weather.sample(series, h, ctx.basis)
        r = risk.classify_sample(s, load_lb)
        levels.append(r.level if r else -1)
        wind.append(_round(s["wind"], 1) if s else None)
        rain.append(_round(s["rain"], 2) if s else None)
        snow.append(_round(s["snow"], 2) if s else None)
    return levels, wind, rain, snow


def _serialize_route(r, rows, ctx, load_lb):
    opt, cps, m = r["option"], r["cps"], r["metrics"]
    geometry, gcum = geo.downsample(opt.coords, opt.cum)
    checkpoints = []
    for cp, row in zip(cps, rows):
        s, rk = row["sample"], row["risk"]
        i0, i1 = geo.segment_indices(gcum, cp["lo"], cp["hi"])
        hl, hw, hr, hs = _hourly(cp, ctx, load_lb)
        checkpoints.append({
            "i": cp["i"], "mile": round(cp["mile"], 1), "lat": round(cp["lat"], 4), "lon": round(cp["lon"], 4),
            "eta": _iso(row["eta"]), "seg": [i0, i1], "miles": round(cp["miles"], 1),
            "wind": _round(s["wind"], 1) if s else None,
            "gust": _round(s["gust"], 1) if s and s["gust"] is not None else None,
            "rain": _round(s["rain"], 2) if s else None,
            "snow": _round(s["snow"], 2) if s else None,
            "level": rk.level if rk else -1,
            "levels": {"wind": rk.wind, "rain": rk.rain, "snow": rk.snow} if rk else None,
            "driver": rk.driver if rk else None,
            "load_driven": bool(rk and rk.load_driven),
            "reason": rk.reason if rk else "No forecast data for this arrival time. It is not treated as safe.",
            "hl": hl, "hw": hw, "hr": hr, "hs": hs,
        })
    return {
        "id": r["id"], "label": r["label"], "via": opt.via, "source": opt.source,
        "distance_mi": round(opt.distance_mi, 1),
        "duration_min": round(opt.duration_s / 60),
        "eta": _iso(rows[-1]["eta"]),
        "rank": r["rank"], "verdict": r["verdict"], "explanation": r["explanation"],
        "unsuitable": m["no_travel_miles"] > 0,
        "metrics": {
            "severe_miles": round(m["severe_miles"], 1), "high_miles": round(m["high_miles"], 1),
            "no_travel_miles": round(m["no_travel_miles"], 1), "unknown_miles": round(m["unknown_miles"], 1),
            "avg_risk": _round(m["avg_risk"], 2), "coverage_pct": round(m["coverage"] * 100),
            "level_miles": [round(x, 1) for x in m["level_miles"]],
            "load_penalty_miles": round(m["load_penalty_miles"], 1),
        },
        "fingerprint": r["fingerprint"], "hotspot": r["hotspot"],
        "geometry": geometry, "checkpoints": checkpoints,
    }


def _load_matrix(routes, ctx, load_lb):
    current = 0 if load_lb <= 30_000 else 1 if load_lb <= 40_000 else 2
    out = []
    for n, (label, rep) in enumerate(LOAD_BANDS):
        per = {}
        for r in routes:
            rows = evaluate_route(r["cps"], ctx, 0, rep)
            per[r["id"]] = metrics_for(r["cps"], rows, r["option"].duration_s)
        best_id, status = risk.pick_best(per)
        out.append({
            "label": label, "is_current": n == current, "recommended": best_id, "status": status,
            "routes": {rid: compact(m) for rid, m in per.items()},
        })
    return out


def plan_trip(*, origin, destination, departure, load_lb, interval_miles, wind_basis="sustained"):
    warnings = []
    options, route_warnings = routing.fetch_routes((origin["lat"], origin["lon"]),
                                                  (destination["lat"], destination["lon"]))
    warnings += route_warnings

    departure = departure.astimezone(timezone.utc)
    base_hour = departure.replace(minute=0, second=0, microsecond=0)
    longest_h = max(o.duration_s for o in options) / 3600
    hours = min(int(max(config.HEATMAP_HOURS, config.ADVISOR_MAX_OFFSET_H + math.ceil(longest_h)) + 2), 16 * 24)

    routes = []
    for letter, opt in zip("ABC", options):
        positions = geo.checkpoint_miles(opt.distance_mi, interval_miles)
        if len(positions) > config.MAX_CHECKPOINTS_PER_ROUTE:
            raise PlanError(f"This trip needs {len(positions)} checkpoints per route. Choose a larger interval (25 or 50 miles).")
        cps = build_checkpoints(opt, positions, geo.stretches(positions, opt.distance_mi))
        routes.append({"id": letter, "label": f"Route {letter}", "option": opt, "cps": cps})

    points = sorted({cp["key"] for r in routes for cp in r["cps"]})
    series_map, weather_warnings = weather.fetch_series(points, base_hour, hours)
    warnings += weather_warnings
    ctx = Context(departure=departure, base_hour=base_hour, series_map=series_map, basis=wind_basis)

    for r in routes:
        r["rows"] = evaluate_route(r["cps"], ctx, 0, load_lb)
        r["metrics"] = metrics_for(r["cps"], r["rows"], r["option"].duration_s)
        r["metrics_pub"] = r["metrics"]
        r["duration_s"] = r["option"].duration_s
        r["fingerprint"] = insights.fingerprint(r["cps"], r["rows"])
        r["hotspot"] = insights.hotspot(r["cps"], r["rows"])

    best_id, status = risk.pick_best({r["id"]: r["metrics"] for r in routes})
    ranked = sorted(routes, key=lambda r: r["metrics"]["key"])
    insights.explain(ranked, status)

    message = None
    if status == "no_safe_route":
        message = "No safe route is available for this load at the forecast arrival times. Every option runs into No Travel conditions. Check the departure advisor for a safer window."
    elif status == "insufficient_data":
        message = "There is not enough forecast data along these routes to verify a safe option, so no route is recommended."

    return {
        "meta": {
            "departure": _iso(departure), "base_hour": _iso(base_hour), "load_lb": load_lb,
            "interval_miles": interval_miles, "wind_basis": wind_basis, "forecast_hours": config.HEATMAP_HOURS,
            "warnings": warnings, "status": status, "message": message,
            "routing_provider": "OSRM", "weather_provider": "Open-Meteo",
        },
        "recommended_route_id": best_id,
        "routes": [_serialize_route(r, r["rows"], ctx, load_lb) for r in sorted(routes, key=lambda x: x["id"])],
        "advisor": build_advisor(routes, ctx, load_lb),
        "load_matrix": _load_matrix(routes, ctx, load_lb),
    }
