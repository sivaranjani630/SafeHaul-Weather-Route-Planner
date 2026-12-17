
"""Open-Meteo weather client with batching, caching and rate-limit handling."""

import time
from datetime import datetime, timedelta, timezone

import requests

from . import config
from .cache import TTLCache

HOURLY = "wind_speed_10m,wind_gusts_10m,rain,showers,snowfall"

CHUNK = 40
_cache = TTLCache(ttl_seconds=1800, max_items=20000)


class Series:
    """Hourly weather values aligned to base_hour."""

    __slots__ = ("wind", "gust", "rain", "snow")

    def __init__(self, hours):
        self.wind = [None] * hours
        self.gust = [None] * hours
        self.rain = [None] * hours
        self.snow = [None] * hours


def snap(lat, lon):
    return round(round(lat * 10) / 10, 1), round(round(lon * 10) / 10, 1)


def _parse_time(text):
    return datetime.strptime(
        text, "%Y-%m-%dT%H:%M"
    ).replace(tzinfo=timezone.utc)


def _num(values, i):
    try:
        value = values[i]
    except (IndexError, TypeError):
        return None

    return None if value is None else float(value)


def _request_weather(points, start, end):
    """Request a batch of locations with controlled retries."""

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

    for attempt in range(4):
        try:
            response = requests.get(
                config.WEATHER_API_URL,
                params=params,
                timeout=config.HTTP_TIMEOUT,
                headers={"User-Agent": config.USER_AGENT},
            )

            if response.status_code == 429:
                retry_after = response.headers.get("Retry-After")

                try:
                    wait = float(retry_after) if retry_after else 60 * (attempt + 1)
                except ValueError:
                    wait = 60 * (attempt + 1)

                last_error = RuntimeError("Open-Meteo HTTP 429 rate limit")

                if attempt < 3:
                    print(
                        f"[WEATHER] Rate limited. Waiting {wait} seconds.",
                        flush=True,
                    )
                    time.sleep(min(wait, 180))
                    continue

                response.raise_for_status()

            response.raise_for_status()

            data = response.json()

            if isinstance(data, dict) and data.get("error"):
                raise ValueError(
                    data.get("reason", "Open-Meteo API error")
                )

            items = data if isinstance(data, list) else [data]

            if len(items) != len(points):
                raise ValueError(
                    f"Expected {len(points)} locations, received {len(items)}"
                )

            return items

        except (requests.RequestException, ValueError, RuntimeError) as exc:
            last_error = exc

            if attempt < 3:
                time.sleep(2 ** attempt)

    raise RuntimeError(f"Open-Meteo request failed: {last_error}")


def _parse_series(points, items, base_hour, hours):
    """Convert API responses into hourly weather series."""

    output = {}

    for point, item in zip(points, items):
        hourly = item.get("hourly") or {}
        times = hourly.get("time") or []

        series = Series(hours)

        for j, timestamp in enumerate(times):
            idx = int(
                (_parse_time(timestamp) - base_hour).total_seconds() // 3600
            )

            if not 0 <= idx < hours:
                continue

            series.wind[idx] = _num(hourly.get("wind_speed_10m"), j)
            series.gust[idx] = _num(hourly.get("wind_gusts_10m"), j)

            rain = _num(hourly.get("rain"), j)
            showers = _num(hourly.get("showers"), j)

            if rain is None and showers is None:
                series.rain[idx] = None
            else:
                series.rain[idx] = (rain or 0.0) + (showers or 0.0)

            series.snow[idx] = _num(hourly.get("snowfall"), j)

        output[point] = series

    return output


def _fetch_chunk(points, start, end, base_hour, hours):
    """Fetch one batch without individual-location fallback."""

    items = _request_weather(points, start, end)
    return _parse_series(points, items, base_hour, hours)


def fetch_series(points, base_hour, hours):
    """Fetch and cache weather forecasts for checkpoint locations."""

    points = list(set(points))

    now = datetime.now(timezone.utc)
    start = base_hour.date()
    last_hour = base_hour + timedelta(hours=hours - 1)

    max_date = (
        now + timedelta(days=config.FORECAST_MAX_DAYS_AHEAD)
    ).date()

    end = min(last_hour.date(), max_date)

    warnings = []
    result = {}

    if start > max_date:
        return (
            {point: None for point in points},
            ["Departure is beyond the available forecast horizon."],
        )

    if last_hour.date() > max_date:
        warnings.append(
            "Part of the trip extends beyond the forecast horizon."
        )

    missing = []

    for point in points:
        cached = _cache.get((point, base_hour, hours))

        if cached is not None:
            result[point] = cached
        else:
            missing.append(point)

    chunks = [
        missing[i:i + CHUNK]
        for i in range(0, len(missing), CHUNK)
    ]

    failed = 0

    for index, chunk in enumerate(chunks):
        if index > 0:
            time.sleep(5)

        try:
            fetched = _fetch_chunk(
                chunk, start, end, base_hour, hours
            )

            for point, series in fetched.items():
                _cache.set(
                    (point, base_hour, hours), series
                )
                result[point] = series

        except Exception as exc:
            print(
                f"[WEATHER ERROR] Batch {index + 1}: {exc}",
                flush=True,
            )

            failed += len(chunk)

            for point in chunk:
                result[point] = None

    if failed:
        warnings.append(
            f"Weather data could not be loaded for {failed} "
            "checkpoint location(s); they are marked 'no data', not safe."
        )

    return result, warnings


def sample(series, idx, basis="sustained"):
    """Return weather values without treating missing data as safe."""

    if series is None or idx < 0 or idx >= len(series.wind):
        return None

    sustained = series.wind[idx]
    gust = series.gust[idx]
    rain = series.rain[idx]
    snow = series.snow[idx]

    if basis == "gust":
        wind = gust
        if wind is None:
            return None
    else:
        wind = sustained
        if wind is None:
            return None

    if rain is None or snow is None:
        return None

    return {
        "wind": wind,
        "sustained": sustained,
        "gust": gust,
        "rain": rain,
        "snow": snow,
    }
