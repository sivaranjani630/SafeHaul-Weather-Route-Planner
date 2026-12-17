"""Risk engine: assessment thresholds, load rules, per-route metrics and the ranking key.

Boundary convention (documented in the README): the assessment tables overlap at their edges
(e.g. rain "0.10-0.25" and "0.25-0.50"), so a band's *lower* bound is inclusive. No Travel for
rain/snow is strictly greater-than (">1.00", ">3.0"); for wind it is ">= 55 mph".
"""
from dataclasses import dataclass

LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL = 0, 1, 2, 3, 4
LEVEL_NAMES = ["Low", "Moderate", "High", "Severe", "No Travel"]

#                 (moderate, high, severe) starts,  no-travel threshold, no-travel inclusive?
WIND_BANDS = ((25.0, 35.0, 45.0), 55.0, True)       # mph
RAIN_BANDS = ((0.10, 0.25, 0.50), 1.00, False)      # in/hr
SNOW_BANDS = ((0.5, 1.0, 2.0), 3.0, False)          # in/hr

HEAVY_LOAD_LB = 30_000    # 45-54 mph wind becomes No Travel above this load
VERY_HEAVY_LOAD_LB = 40_000  # 35-44 mph wind becomes Severe above this load

MIN_COVERAGE_TO_RECOMMEND = 0.5


def _band(value, bands):
    starts, nt, nt_inclusive = bands
    if value is None:
        return None
    if (value >= nt) if nt_inclusive else (value > nt):
        return NO_TRAVEL
    level = LOW
    for i, start in enumerate(starts):
        if value >= start:
            level = i + 1
    return level


def classify_wind(mph):
    return _band(mph, WIND_BANDS)


def classify_rain(in_hr):
    return _band(in_hr, RAIN_BANDS)


def classify_snow(in_hr):
    return _band(in_hr, SNOW_BANDS)


def apply_wind_load_rules(wind_mph, base_level, load_lb):
    """Returns (level, rule_text | None) after the special load rules."""
    if 45 <= wind_mph < 55 and load_lb > HEAVY_LOAD_LB:
        return NO_TRAVEL, f"{wind_mph:.0f} mph wind with a {load_lb:,} lb load (over {HEAVY_LOAD_LB:,} lb) is No Travel"
    if 35 <= wind_mph < 45 and load_lb > VERY_HEAVY_LOAD_LB:
        if base_level < SEVERE:
            return SEVERE, f"{wind_mph:.0f} mph wind with a {load_lb:,} lb load (over {VERY_HEAVY_LOAD_LB:,} lb) is raised to Severe"
    return base_level, None


@dataclass(frozen=True)
class CheckpointRisk:
    level: int
    wind: int
    rain: int
    snow: int
    driver: str          # hazard that sets the overall level: wind / rain / snow
    load_driven: bool    # True when the load rules made this checkpoint worse
    reason: str


def classify_checkpoint(wind_mph, rain_in_hr, snow_in_hr, load_lb):
    """Overall level = the highest of the three hazard levels (documented assumption)."""
    w0 = classify_wind(wind_mph)
    wind_level, rule = apply_wind_load_rules(wind_mph, w0, load_lb)
    rain_level = classify_rain(rain_in_hr)
    snow_level = classify_snow(snow_in_hr)

    levels = {"wind": wind_level, "rain": rain_level, "snow": snow_level}
    level = max(levels.values())
    driver = next(h for h in ("wind", "rain", "snow") if levels[h] == level)
    base_level = max(w0, rain_level, snow_level)

    parts = [f"Wind {wind_mph:.0f} mph: {LEVEL_NAMES[w0]}",
             f"rain {rain_in_hr:.2f} in/hr: {LEVEL_NAMES[rain_level]}",
             f"snow {snow_in_hr:.2f} in/hr: {LEVEL_NAMES[snow_level]}"]
    reason = "; ".join(parts) + "."
    if rule:
        reason += f" Load rule: {rule}."
    return CheckpointRisk(level, wind_level, rain_level, snow_level, driver, level > base_level, reason)


def classify_sample(sample, load_lb):
    """sample = {'wind','rain','snow',...} or None when forecast data is missing (never treated as safe)."""
    if sample is None:
        return None
    return classify_checkpoint(sample["wind"], sample["rain"], sample["snow"], load_lb)


def route_metrics(miles, levels, baseline_levels=None):
    """Miles-weighted metrics. `levels[i]` is None where weather is unknown.

    severe_miles  = miles rated Severe *or worse* (a No Travel mile is at least as bad as a Severe one)
    high_miles    = miles rated exactly High
    avg_risk      = miles-weighted mean level (0-4) over miles with known weather
    """
    level_miles = [0.0] * 5
    unknown = 0.0
    for m, lv in zip(miles, levels):
        if lv is None:
            unknown += m
        else:
            level_miles[lv] += m
    total = sum(miles)
    known = total - unknown
    avg = sum(i * level_miles[i] for i in range(5)) / known if known > 0 else None

    load_penalty = 0.0
    if baseline_levels:
        for m, lv, base in zip(miles, levels, baseline_levels):
            if lv is not None and base is not None and lv > base:
                load_penalty += m

    return {
        "total_miles": total,
        "level_miles": level_miles,
        "severe_miles": level_miles[SEVERE] + level_miles[NO_TRAVEL],
        "high_miles": level_miles[HIGH],
        "no_travel_miles": level_miles[NO_TRAVEL],
        "unknown_miles": unknown,
        "coverage": (known / total) if total > 0 else 0.0,
        "avg_risk": avg,
        "load_penalty_miles": load_penalty,
    }


def rank_key(m, duration_s):
    """Lexicographic key implementing the assessment's priority order (lower is better):

      0. (safety gate) routes with a No Travel checkpoint, or with too little forecast data to judge, go last
      1. fewest Severe miles   2. fewest High miles   3. lowest average risk   4. shortest travel time
    """
    avg = m["avg_risk"] if m["avg_risk"] is not None else 4.0
    return (
        m["no_travel_miles"] > 0,
        m["coverage"] < MIN_COVERAGE_TO_RECOMMEND,
        round(m["severe_miles"], 1),
        round(m["high_miles"], 1),
        round(avg, 2),
        round(duration_s / 60.0),
    )


def pick_best(metrics_by_route):
    """metrics_by_route: {route_id: metrics-with-'key'}. Returns (best_id | None, status).

    status: 'ok' | 'no_safe_route' | 'insufficient_data'
    """
    if not metrics_by_route:
        return None, "no_safe_route"
    best_id = min(metrics_by_route, key=lambda r: metrics_by_route[r]["key"])
    m = metrics_by_route[best_id]
    if m["no_travel_miles"] > 0:
        return None, "no_safe_route"
    if m["coverage"] < MIN_COVERAGE_TO_RECOMMEND:
        return None, "insufficient_data"
    return best_id, "ok"
