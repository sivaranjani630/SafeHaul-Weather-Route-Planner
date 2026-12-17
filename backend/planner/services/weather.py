"""Open-Meteo forecast client: batched, de-duplicated on a 0.1 degree grid, cached and parallel."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import requests

from . import config
from .cache import TTLCache

HOURLY = "wind_speed_10m,wind_gusts_10m,rain,showers,snowfall"
CHUNK = 40
_cache = TTLCache(ttl_seconds=1800, max_items=20000)


class Series:
    """Hourly values aligned to `base_hour` (index 0 = base_hour). Missing hours are None."""

    __slots__ = ("wind", "gust", "rain", "snow")

    def __init__(self, hours):
        self.wind = [None] * hours
        self.gust = [None] * hours
        self.rain = [None] * hours
        self.snow = [None] * hours


def snap(lat, lon):
    """Forecast models are ~0.1 degree wide, so nearby checkpoints (and shared road) reuse one request."""
    return round(round(lat * 10) / 10, 1), round(round(lon * 10) / 10, 1)


def _parse_time(text):
    return datetime.strptime(text, "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)


def _num(values, i):
    try:
        v = values[i]
    except (IndexError, TypeError):
        return None
    return None if v is None else float(v)


def _fetch_chunk(points, start, end, base_hour, hours):
    params = {
        "latitude": ",".join(f"{lat:.1f}" for lat, _ in points),
        "longitude": ",".join(f"{lon:.1f}" for _, lon in points),
        "hourly": HOURLY,
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timezone": "GMT",
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
    }
    last_error = None
    for attempt in range(2):
        try:
            resp = requests.get(config.WEATHER_API_URL, params=params, timeout=config.HTTP_TIMEOUT,
                                headers={"User-Agent": config.USER_AGENT})
            if resp.status_code == 429 and attempt == 0:
                continue
            data = resp.json()
            if isinstance(data, dict) and data.get("error"):
                raise ValueError(data.get("reason", "weather API error"))
            resp.raise_for_status()
            break
        except (requests.RequestException, ValueError) as exc:
            last_error = exc
            data = None
    if data is None:
        raise RuntimeError(str(last_error))

    items = data if isinstance(data, list) else [data]
    out = {}
    for point, item in zip(points, items):
        hourly = item.get("hourly") or {}
        times = hourly.get("time") or []
        series = Series(hours)
        for j, t in enumerate(times):
            idx = int((_parse_time(t) - base_hour).total_seconds() // 3600)
            if not 0 <= idx < hours:
                continue
            series.wind[idx] = _num(hourly.get("wind_speed_10m"), j)
            series.gust[idx] = _num(hourly.get("wind_gusts_10m"), j)
            rain, showers = _num(hourly.get("rain"), j), _num(hourly.get("showers"), j)
            series.rain[idx] = None if rain is None and showers is None else (rain or 0.0) + (showers or 0.0)
            series.snow[idx] = _num(hourly.get("snowfall"), j)
        out[point] = series
    return out


def fetch_series(points, base_hour, hours):
    """points: iterable of snapped (lat, lon). Returns ({point: Series | None}, warnings)."""
    now = datetime.now(timezone.utc)
    start = base_hour.date()
    last_hour = base_hour + timedelta(hours=hours - 1)
    max_date = (now + timedelta(days=config.FORECAST_MAX_DAYS_AHEAD)).date()
    end = min(last_hour.date(), max_date)
    warnings = []
    result = {}

    if start > max_date:
        return {p: None for p in points}, ["The departure is beyond the 16-day forecast horizon; no weather data is available."]
    if last_hour.date() > max_date:
        warnings.append("Part of the trip extends past the forecast horizon; those checkpoints are shown as 'no data'.")

    missing = []
    for p in points:
        cached = _cache.get((p, base_hour, hours))
        if cached is not None:
            result[p] = cached
        else:
            missing.append(p)

    chunks = [missing[i:i + CHUNK] for i in range(0, len(missing), CHUNK)]
    failed = 0

    def work(chunk):
        return _fetch_chunk(chunk, start, end, base_hour, hours)

    if chunks:
        with ThreadPoolExecutor(max_workers=min(4, len(chunks))) as pool:
            futures = [(chunk, pool.submit(work, chunk)) for chunk in chunks]
            for chunk, fut in futures:
                try:
                    got = fut.result()
                except Exception:  # noqa: BLE001 - a failed chunk must not abort the plan
                    failed += len(chunk)
                    for p in chunk:
                        result[p] = None
                    continue
                for p, series in got.items():
                    _cache.set((p, base_hour, hours), series)
                    result[p] = series

    if failed:
        warnings.append(f"Weather data could not be loaded for {failed} checkpoint location(s); they are marked 'no data', not safe.")
    return result, warnings


def sample(series, idx, basis="sustained"):
    """Weather at hour index `idx` or None if any needed value is missing. Never defaults to 'calm'."""
    if series is None or idx < 0 or idx >= len(series.wind):
        return None
    sustained, gust = series.wind[idx], series.gust[idx]
    rain, snow = series.rain[idx], series.snow[idx]
    wind = gust if basis == "gust" else sustained
    if wind is None or rain is None or snow is None:
        return None
    return {"wind": wind, "sustained": sustained, "gust": gust, "rain": rain, "snow": snow}
