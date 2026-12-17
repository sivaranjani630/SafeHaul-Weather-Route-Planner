"""Runtime configuration read straight from the environment (keeps services Django-free and unit-testable)."""
import os

OSRM_URL = os.getenv("OSRM_URL", "https://router.project-osrm.org").rstrip("/")
WEATHER_API_URL = os.getenv("WEATHER_API_URL", "https://api.open-meteo.com/v1/forecast")
GEOCODE_API_URL = os.getenv("GEOCODE_API_URL", "https://geocoding-api.open-meteo.com/v1/search")
HTTP_TIMEOUT = float(os.getenv("HTTP_TIMEOUT", "25"))
TRUCK_TIME_FACTOR = float(os.getenv("TRUCK_TIME_FACTOR", "1.12"))
USER_AGENT = "SafeHaul/1.0 (weather-aware truck routing assessment)"

MAX_CHECKPOINTS_PER_ROUTE = 400
FORECAST_MAX_DAYS_AHEAD = 15          # Open-Meteo serves up to 16 days including today
HEATMAP_HOURS = 48                    # slider range: 0..48 h after departure
ADVISOR_MAX_OFFSET_H = 24
ADVISOR_STEP_H = 2

# SafeStop Intelligence Configuration

SAFESTOP_OVERPASS_URL = os.getenv(
    "SAFESTOP_OVERPASS_URL",
    "https://ovp.dresel.systems/api-na/interpreter"
    
)

SAFESTOP_SEARCH_RADIUS_M = 25000
SAFESTOP_CACHE_TTL = 21600
SAFESTOP_MAX_RESULTS = 15

