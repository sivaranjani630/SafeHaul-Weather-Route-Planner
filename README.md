# SafeHaul: weather- and load-aware truck routing

React + Django app for the Spotter Full Stack Developer assessment. A driver enters an origin, destination,
departure time and load weight. SafeHaul fetches three routes, reads the forecast **at the time the truck reaches each
checkpoint**, rates every checkpoint with the assessment's risk and load rules, ranks the routes in the required
priority order and shows everything on a map with a 0-48 hour forecast heatmap.

## What sets it apart

| Feature | What it does |
| --- | --- |
| **Load impact, made visible** | Every checkpoint says whether *your load weight* raised its rating. Route cards show "N mi rated worse by your load", and the **Load impact** tab shows whether the best route changes below 30,000 lb, between 30,000 and 40,000 lb, and above 40,000 lb. |
| **Honest about missing data** | Missing forecast is shown as "No data" and never treated as safe. A route with too little forecast coverage cannot be recommended. |
| **"No safe route" is a valid answer** | A route with any No Travel checkpoint is ranked last and marked Unsuitable. If every route is unsuitable, no route is recommended. |
| **Explains every ranking** | Each route has a plain-language reason that names the deciding criterion (Severe miles, then High miles, then average risk, then time). |
| **Departure advisor** | Re-scores all routes for departures over the next 24 h from the forecast already fetched (no extra API calls). It only suggests waiting when the forecast shows a real improvement. |
| **Safety fingerprint and worst stretch** | Each route is labelled by its dominant hazard (wind, rain, snow, mixed, low exposure), with its longest worst-rated stretch and a button to jump to it on the map. |
| **Gust mode** | Optional conservative mode that rates wind using gusts instead of sustained speed. |
| **Route diversity fallback** | If OSRM returns fewer than three alternatives, via-waypoint probing finds extra distinct routes. |
| **Driver brief** | One click copies a short text summary of the selected route. |

## Architecture

```
frontend/  React 18 + Vite, Leaflet (+ leaflet.heat), plain CSS
backend/   Django + Django REST Framework
  planner/services/
    routing.py     OSRM alternatives (+ via-waypoint fallback), maneuver-based time profile
    geo.py         distances along the polyline, checkpoint sampling, polyline thinning
    weather.py     Open-Meteo client: batched, de-duplicated (0.1 degree grid), cached, parallel
    risk.py        thresholds, load rules, metrics, ranking key (pure functions)
    evaluation.py  checkpoint ETA -> forecast lookup -> risk
    insights.py    explanations, fingerprint, worst stretch
    advisor.py     departure advisor
    planner.py     orchestration + response shape
```

Provider choices: routing is OSRM (public demo server by default, set `OSRM_URL` to self-host), weather is Open-Meteo
(no API key), place search is the Open-Meteo geocoder, map tiles are CARTO/OpenStreetMap.

## Run locally

```bash
# 1. API
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py runserver                              # http://127.0.0.1:8000

# 2. UI (second terminal)
cd frontend
npm install
npm run dev                                             # http://localhost:5173 (proxies /api to :8000)
```

Single-service build (what the Docker image does): `cd frontend && npm run build` writes to `backend/frontend_dist`,
then Django serves the app and the API from one URL.

### Tests

```bash
cd backend
python manage.py test planner        # or: python -m unittest discover -s planner/tests -t .
```

The tests cover threshold boundaries, all three load rules, ranking priority, the No Travel and missing-data safety
behaviour, checkpoint spacing, ETA-based lookups, the departure advisor and the load matrix. The end-to-end plan tests
use fake routing and weather, so they run offline.

### Deploy

`Dockerfile` builds the React app and serves everything with gunicorn + WhiteNoise. On Render, Railway or Fly.io create a
web service from this repo using the Dockerfile and set `DJANGO_SECRET_KEY` (and optionally `DJANGO_ALLOWED_HOSTS`,
`OSRM_URL`). Copy `backend/.env.example` for the full list.

## API

`POST /api/plan/`

```json
{
  "origin": {"label": "Dallas, TX", "lat": 32.78, "lon": -96.80},
  "destination": {"label": "Denver, CO", "lat": 39.74, "lon": -104.98},
  "departure": "2026-12-16T14:00:00Z",
  "load_lb": 52000,
  "interval_miles": 25,
  "wind_basis": "sustained"
}
```

Returns `routes[]` (geometry, `checkpoints[]` with ETA, weather, level, reason and 49 hourly levels for the heatmap
slider, metrics, explanation, fingerprint, worst stretch), `recommended_route_id` (null when none is safe),
`advisor`, `load_matrix` and `meta` (status, warnings). `GET /api/geocode/?q=` returns place suggestions
(`"lat, lon"` text is also accepted). `GET /api/health/` is a liveness check. Errors are `{"detail": "..."}`.

## Assumptions (please read)

1. **Combining hazards.** The assessment does not define how wind, rain and snow combine. A checkpoint's overall level is
   the **highest** of the three hazard levels, after the load rules are applied to wind.
2. **Overlapping band edges.** The tables overlap at their edges (e.g. rain "0.10-0.25" and "0.25-0.50"). A band's lower
   bound is inclusive, so 0.25 in/hr is High. No Travel is `>= 55 mph` for wind and strictly `> 1.00` in/hr rain and
   `> 3.0` in/hr snow, as written.
3. **Load rules** use strict "greater than": 30,000 lb exactly does not trigger the No Travel rule; 40,000 lb exactly does
   not trigger the Severe rule. Wind in `[45, 55)` mph and `[35, 45)` mph is used for the two ranges.
4. **Miles.** Each checkpoint represents the stretch of road halfway to its neighbours, so risk miles tile the route exactly.
   "Severe miles" counts Severe *or worse* (No Travel is at least as bad); "High miles" counts exactly High; average risk is the
   miles-weighted mean of levels 0 to 4 over miles that have forecast data.
5. **Ranking** follows the assessment order: fewest Severe miles, fewest High miles, lowest average risk, shortest time
   (compared at 0.1 mile, 0.01 risk and 1 minute precision). Two proposed safety gates come first: routes with a No Travel
   checkpoint, and routes with under 50% forecast coverage, rank last and cannot be recommended.
6. **Arrival time.** ETA at a checkpoint = departure + OSRM travel time to that mile (interpolated between maneuvers),
   multiplied by `TRUCK_TIME_FACTOR` (default 1.12) because the public OSRM profile is for cars. The forecast hour used is
   the nearest hour to the ETA.
7. **Units.** Open-Meteo is requested in mph and inches. Rain is `rain + showers` per hour; snow is hourly snowfall in inches.
8. **Slider.** The 0-48 h slider shows a corridor snapshot at the chosen hour after departure (all checkpoints of all routes,
   with your load rules), next to the "My trip" view that uses each checkpoint's own ETA.

## Limitations

- OSRM's demo server is rate limited, uses a car profile (no height/weight/hazmat restrictions) and may return fewer than three
  distinct alternatives for short trips; the app says so when it happens.
- Forecasts are available up to about 16 days ahead; checkpoints beyond that are shown as "No data".
- Hourly model data is about 10 km resolution, so it can miss very local gusts or storm cells.
- The place search finds cities and towns, not street addresses (type "lat, lon" for an exact point).
- Times are shown in the browser's time zone.
- This is a planning aid, not a substitute for the driver's judgment or official road and weather advisories.

## Suggested Loom outline (5-10 min)

1. The problem and one sample trip (1 min). 2. Plan a heavy load, show the three routes and the explanation (2 min).
3. Click checkpoints: ETA-based forecast and the "your load raised this rating" reason (1.5 min).
4. Scrub the 0-48 h heatmap (1 min). 5. Load impact tab: change the load and re-plan (1 min).
6. Departure advisor (1 min). 7. Code tour: `risk.py`, `planner.py`, tests (2 min).
