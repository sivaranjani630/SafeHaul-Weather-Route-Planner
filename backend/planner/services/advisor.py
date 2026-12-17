"""Smart Departure Advisor: re-scores every route for later departures using the forecast already fetched.

No extra API calls, and it never assumes that waiting helps: it only suggests a delay when the forecast says so.
"""
from datetime import timedelta

from . import config, risk
from .evaluation import compact, evaluate_route, metrics_for


def _materially_better(cand, base):
    ds = base["severe_miles"] - cand["severe_miles"]
    if ds >= 1:
        return True
    if ds <= -1:
        return False
    dh = base["high_miles"] - cand["high_miles"]
    if dh >= 5:
        return True
    if dh <= -5:
        return False
    if cand["avg_risk"] is None or base["avg_risk"] is None:
        return False
    return base["avg_risk"] - cand["avg_risk"] >= 0.15


def build_advisor(routes, ctx, load_lb):
    options = []
    for off in range(0, config.ADVISOR_MAX_OFFSET_H + 1, config.ADVISOR_STEP_H):
        per = {}
        for r in routes:
            rows = evaluate_route(r["cps"], ctx, off, load_lb)
            per[r["id"]] = metrics_for(r["cps"], rows, r["option"].duration_s)
        best_id, status = risk.pick_best(per)
        top_id = best_id or min(per, key=lambda rid: per[rid]["key"])
        options.append({
            "offset_h": off,
            "depart_at": (ctx.departure + timedelta(hours=off)).isoformat().replace("+00:00", "Z"),
            "route_id": top_id,
            "status": status,
            "metrics": compact(per[top_id]),
            "_key": per[top_id]["key"],
        })

    baseline = options[0]
    viable = [o for o in options if o["status"] == "ok"]
    rec = {"kind": "go", "offset_h": 0, "route_id": baseline["route_id"],
           "text": "Leaving at your chosen time is as good as any departure in the next 24 hours."}

    if baseline["status"] != "ok" and viable:
        win = min(viable, key=lambda o: (o["_key"], o["offset_h"]))
        first = min(viable, key=lambda o: o["offset_h"])
        pick = first if first["_key"] == win["_key"] else win
        rec = {"kind": "window", "offset_h": pick["offset_h"], "route_id": pick["route_id"],
               "text": f"No safe option at your chosen time. Leaving {pick['offset_h']} h later on Route "
                       f"{pick['route_id']} opens a viable window."}
    elif baseline["status"] != "ok":
        rec = {"kind": "none", "offset_h": None, "route_id": None,
               "text": "No safe or verifiable departure found in the next 24 hours. Re-check the forecast before moving."}
    else:
        better = [o for o in viable if o["offset_h"] > 0 and _materially_better(o["metrics"], baseline["metrics"])]
        if better:
            pick = min(better, key=lambda o: (o["_key"], o["offset_h"]))
            b, c = baseline["metrics"], pick["metrics"]
            if c["severe_miles"] < b["severe_miles"] - 0.9:
                gain = f"cuts Severe miles from {b['severe_miles']:.0f} to {c['severe_miles']:.0f}"
            elif c["high_miles"] < b["high_miles"] - 4.9:
                gain = f"cuts High-risk miles from {b['high_miles']:.0f} to {c['high_miles']:.0f}"
            else:
                gain = f"lowers average risk from {b['avg_risk']:.2f} to {c['avg_risk']:.2f}"
            rec = {"kind": "wait", "offset_h": pick["offset_h"], "route_id": pick["route_id"],
                   "text": f"Leaving {pick['offset_h']} h later on Route {pick['route_id']} {gain}."}

    for o in options:
        o.pop("_key")
    return {"options": options, "recommendation": rec}
