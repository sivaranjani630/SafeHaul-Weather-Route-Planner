"""Plain-language explanations, safety fingerprint and hotspot detection."""
from .risk import HIGH, LEVEL_NAMES, NO_TRAVEL, SEVERE

HAZARD_LABEL = {"wind": "wind", "rain": "heavy rain", "snow": "snow"}


def _plural(n, word):
    return f"{n:.0f} {word}"


def fingerprint(cps, rows):
    """Which weather hazard dominates this route, and how much of it is exposed."""
    known = sum(cp["miles"] for cp, r in zip(cps, rows) if r["risk"])
    if known <= 0:
        return {"dominant": "unknown", "label": "No forecast data", "exposure": {"wind": 0, "rain": 0, "snow": 0}}
    weighted = {"wind": 0.0, "rain": 0.0, "snow": 0.0}
    exposed = {"wind": 0.0, "rain": 0.0, "snow": 0.0}
    for cp, r in zip(cps, rows):
        if not r["risk"]:
            continue
        for h in weighted:
            lv = getattr(r["risk"], h)
            weighted[h] += lv * cp["miles"]
            if lv >= 1:
                exposed[h] += cp["miles"]
    exposure = {h: round(100 * exposed[h] / known) for h in exposed}
    ordered = sorted(weighted, key=weighted.get, reverse=True)
    top, second = ordered[0], ordered[1]
    if weighted[top] <= 0:
        dominant, label = "calm", "Low weather exposure"
    elif weighted[second] >= 0.6 * weighted[top]:
        dominant, label = "mixed", f"Mixed: {HAZARD_LABEL[top]} + {HAZARD_LABEL[second]}"
    else:
        dominant, label = top, f"{HAZARD_LABEL[top].capitalize()} exposure"
    return {"dominant": dominant, "label": label, "exposure": exposure}


def hotspot(cps, rows):
    """Longest continuous stretch at the route's worst level (only reported from High upward)."""
    levels = [r["risk"].level if r["risk"] else -1 for r in rows]
    worst = max(levels, default=-1)
    if worst < HIGH:
        return None
    best_run, run = None, None
    for i, lv in enumerate(levels):
        if lv == worst:
            run = [i, i] if run is None else [run[0], i]
        else:
            run = None
        if run and (best_run is None or _span(cps, run) > _span(cps, best_run)):
            best_run = list(run)
    a, b = best_run
    drivers = {rows[i]["risk"].driver for i in range(a, b + 1)}
    load_driven = any(rows[i]["risk"].load_driven for i in range(a, b + 1))
    return {
        "level": worst,
        "level_name": LEVEL_NAMES[worst],
        "start_mile": round(cps[a]["lo"]),
        "end_mile": round(cps[b]["hi"]),
        "cause": " + ".join(HAZARD_LABEL[d] for d in sorted(drivers)),
        "load_driven": load_driven,
        "checkpoint_index": a,
    }


def _span(cps, run):
    return cps[run[1]]["hi"] - cps[run[0]]["lo"]


def _difference(better, worse):
    """Noun phrase for the first criterion (in the assessment's priority order) where `better` beats `worse`."""
    mb, mw = better["metrics"], worse["metrics"]
    wl = worse["label"]
    if mw["no_travel_miles"] > 0 and mb["no_travel_miles"] == 0:
        return f"no No Travel miles (vs {mw['no_travel_miles']:.0f} on {wl})"
    if mw["coverage"] < 0.5 <= mb["coverage"]:
        return f"verified forecast coverage ({wl} has too little data)"
    if mw["severe_miles"] - mb["severe_miles"] >= 0.1:
        return f"{mb['severe_miles']:.0f} Severe miles vs {mw['severe_miles']:.0f} on {wl}"
    if mw["high_miles"] - mb["high_miles"] >= 0.1:
        return f"equal Severe miles but fewer High-risk miles ({mb['high_miles']:.0f} vs {mw['high_miles']:.0f} on {wl})"
    if (mw["avg_risk"] or 0) - (mb["avg_risk"] or 0) >= 0.005:
        return f"a lower average risk ({mb['avg_risk']:.2f} vs {mw['avg_risk']:.2f} on {wl})"
    saved = (worse["duration_s"] - better["duration_s"]) / 60
    if saved >= 1:
        return f"equal weather risk and {saved:.0f} min less driving than {wl}"
    return "equal weather risk and similar travel time"


def explain(ranked, status):
    """Mutates each route dict in `ranked` (best first) with 'rank', 'verdict' and 'explanation'."""
    best = ranked[0]
    for idx, r in enumerate(ranked):
        m = r["metrics"]
        r["rank"] = idx + 1
        if m["no_travel_miles"] > 0:
            r["verdict"] = "Unsuitable"
            r["explanation"] = (f"{r['label']} has {m['no_travel_miles']:.0f} miles of No Travel conditions at the "
                                f"forecast arrival time, so it is not recommended.")
        elif m["coverage"] < 0.5:
            r["verdict"] = "Unverified"
            r["explanation"] = f"Only {m['coverage'] * 100:.0f}% of {r['label']} has forecast data, so its safety cannot be confirmed."
        elif idx == 0 and status == "ok":
            r["verdict"] = "Recommended"
            if len(ranked) == 1:
                r["explanation"] = f"{r['label']} is the only route the routing provider returned."
            else:
                r["explanation"] = f"{r['label']} is recommended: it has {_difference(r, ranked[1])}."
        else:
            r["verdict"] = f"Rank {idx + 1}"
            r["explanation"] = f"{r['label']} ranks lower than {best['label']}, which has {_difference(best, r)}."
    return ranked
