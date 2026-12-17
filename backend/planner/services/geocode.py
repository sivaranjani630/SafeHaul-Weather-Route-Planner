import re

import requests

from . import config
from .cache import TTLCache

_cache = TTLCache(ttl_seconds=86400, max_items=2000)
_COORD = re.compile(r"^\s*(-?\d{1,2}(?:\.\d+)?)\s*,\s*(-?\d{1,3}(?:\.\d+)?)\s*$")


def search(query, count=6):
    m = _COORD.match(query)
    if m:
        lat, lon = float(m.group(1)), float(m.group(2))
        if -90 <= lat <= 90 and -180 <= lon <= 180:
            return [{"label": f"{lat:.4f}, {lon:.4f}", "lat": lat, "lon": lon}]
    key = query.lower().strip()
    cached = _cache.get(key)
    if cached is not None:
        return cached
    resp = requests.get(
        config.GEOCODE_API_URL,
        params={"name": query, "count": count, "language": "en", "format": "json"},
        timeout=config.HTTP_TIMEOUT,
        headers={"User-Agent": config.USER_AGENT},
    )
    resp.raise_for_status()
    results = []
    for r in resp.json().get("results", []) or []:
        bits = [r.get("name"), r.get("admin1"), r.get("country_code")]
        results.append({"label": ", ".join(b for b in bits if b), "lat": r["latitude"], "lon": r["longitude"]})
    _cache.set(key, results)
    return results
