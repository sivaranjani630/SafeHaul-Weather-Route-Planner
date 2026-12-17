# SafeHaul – Weather- and Load-Aware Truck Route Planner

**SafeHaul** is a full-stack truck route planning application that helps drivers and logistics users make more informed travel decisions by considering weather conditions, estimated arrival times, and truck load weight.

Unlike conventional route planners that mainly focus on distance and travel time, SafeHaul evaluates weather-related risks at different checkpoints along a journey and compares alternative routes based on safety.

**Live Application:** https://safehaul-weather-route-planner.onrender.com

---

## 1. Problem Statement

Traditional route planning systems primarily focus on finding the shortest or fastest route between two locations.

However, truck transportation involves additional challenges:

- Heavy loads can increase the impact of certain weather conditions.
- Strong winds, heavy rainfall, and snowfall can create hazardous driving conditions.
- Weather conditions can change throughout a journey.
- A route that appears safe at departure may encounter severe weather later.
- Drivers need more information than distance and estimated travel time to make informed route decisions.

Most basic route planners do not provide a combined view of weather conditions, load-related risk, and checkpoint-level safety information.

## 2. Proposed Solution

SafeHaul addresses these challenges through a weather- and load-aware route planning system.

The user enters an origin, destination, departure time, and truck load weight. The application retrieves alternative routes, estimates arrival times at checkpoints, obtains weather forecasts for those estimated arrival times, and evaluates the risk at each checkpoint.

It then ranks the available routes using safety-related criteria and presents the results through an interactive map and supporting visualizations.

The application also provides a departure advisor, load impact analysis, weather heatmap, and route explanations to help users understand the planning results.

---

## 3. Key Features

### 3.1 Intelligent Route Planning

- Accepts origin and destination locations.
- Supports departure time and truck load weight inputs.
- Fetches up to three alternative routes using OSRM.
- Uses via-waypoint probing as a fallback when OSRM returns fewer than three alternatives.
- Calculates route distance and estimated travel time.
- Compares routes using weather-related risk information.

### 3.2 Weather-Aware Checkpoint Analysis

SafeHaul divides each route into checkpoints to evaluate weather conditions along the journey.

For every checkpoint, the application:

- Calculates the estimated arrival time.
- Retrieves the nearest hourly weather forecast for that arrival time.
- Evaluates wind speed, rainfall, and snowfall.
- Assigns a risk level based on the configured assessment thresholds.
- Displays the associated risk explanation.

This approach evaluates weather at the estimated time the truck reaches a checkpoint rather than using only the weather at departure.

### 3.3 Load Impact Analysis

Truck load weight can influence the risk associated with certain weather conditions.

SafeHaul applies load-related rules to wind risk and makes their effects visible.

Features include:

- Evaluates risk using the entered load weight.
- Identifies checkpoints where the load increases the risk rating.
- Explains why a checkpoint received a higher rating.
- Displays the distance affected by load-related risk changes.
- Provides a Load Impact tab to compare route results across different weight ranges.

The load comparison considers:
- Below 30,000 lb
- Between 30,000 and 40,000 lb
- Above 40,000 lb

This helps users understand how different load weights can influence route safety.

### 3.4 Interactive Route Map

The map provides a visual representation of the available routes.

Features include:

- Displays alternative routes using different colours.
- Highlights the selected route.
- Shows start and destination markers.
- Displays checkpoint markers along the journey.
- Allows users to select routes and checkpoints.
- Highlights weather-related risk sections.

The map helps users understand the geographical distribution of route risks.

### 3.5 Weather Risk Heatmap

The heatmap provides a visual overview of weather-related risk across all available routes.

Features include:

- Displays weather risk across the route corridor.
- Provides a forecast slider covering 0–48 hours.
- Shows risk changes at different forecast hours.
- Uses colour-based visualization to represent risk levels.
- Allows users to explore forecast conditions at different times.

The heatmap provides a corridor-wide forecast snapshot, while the checkpoint analysis uses each checkpoint's estimated arrival time.

### 3.6 Departure Advisor

The Departure Advisor helps users understand whether changing the departure time could improve route conditions.

Features include:

- Evaluates alternative departure times over the next 24 hours.
- Recalculates route risk using the already retrieved forecast data.
- Compares risk conditions between departure options.
- Suggests waiting only when the forecast indicates a meaningful improvement.

This helps users make better-informed departure decisions.

### 3.7 Route Risk Ranking and Explanations

SafeHaul compares routes using a defined priority order.

The ranking considers:

1. Fewer Severe-or-worse miles.
2. Fewer High-risk miles.
3. Lower average risk.
4. Shorter travel time.

Additional safety checks ensure that routes with No Travel checkpoints or insufficient forecast coverage are ranked last and cannot be recommended.

Each route also includes a plain-language explanation describing the deciding ranking criterion.

### 3.8 Safety Fingerprint and Worst Stretch

Each route receives a safety fingerprint based on its dominant weather hazard.

Possible categories include:

- Wind
- Rain
- Snow
- Mixed hazards
- Low exposure

The application also identifies the longest stretch with the worst-rated conditions.

Users can select the corresponding action to locate that stretch on the map.

### 3.9 Gust Mode

SafeHaul includes an optional conservative wind assessment mode.

Instead of evaluating wind using only sustained wind speed, users can enable gust mode to evaluate wind conditions using gust speeds.

This provides an additional perspective when assessing potentially hazardous wind conditions.

### 3.10 Driver Brief

The Driver Brief feature generates a short text summary of the selected route.

Users can copy the summary to communicate important route information more easily.

### 3.11 Missing Forecast Handling

SafeHaul does not automatically treat missing weather information as safe conditions.

- Missing forecast information is displayed as No Data.
- Routes with insufficient forecast coverage cannot be recommended.
- Forecast coverage is considered during route ranking.

This helps prevent incomplete weather information from being interpreted as a safe journey.

### 3.12 No Safe Route Handling

SafeHaul does not force a recommendation when every available route is unsuitable.

- A route containing a No Travel checkpoint is marked Unsuitable.
- Such routes are ranked last.
- If every route is unsuitable, no route is recommended.

This ensures that the application can communicate unsafe conditions rather than always selecting a route.

---

## 4. Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React 18, JavaScript, Vite |
| Styling | CSS |
| Maps | Leaflet, React-Leaflet |
| Heatmap | Leaflet.heat |
| Backend | Python, Django |
| API | Django REST Framework |
| Routing | OSRM |
| Weather Data | Open-Meteo |
| Geocoding | Open-Meteo Geocoding API |
| Deployment | Docker, Render |
| Web Server | Gunicorn |
| Static File Serving | WhiteNoise |
| Version Control | Git, GitHub |

### External Services

**OSRM:** Provides route geometry, alternative routes, and travel-time information.

**Open-Meteo:** Provides hourly weather forecasts and location search functionality.

**Leaflet:** Provides interactive map visualization.

**Render:** Hosts the application as a Docker-based web service.

---

## 5. System Architecture

SafeHaul follows a React frontend and Django backend architecture.

```text
                USER
                  |
                  v
          REACT FRONTEND
             (Vite)
                  |
                  v
          DJANGO REST API
                  |
                  v
          PLANNER ORCHESTRATION
                  |
       +----------+-----------+
       |          |           |
       v          v           v
    ROUTING    WEATHER      RISK
     OSRM     OPEN-METEO   EVALUATION
       |          |           |
       +----------+-----------+
                  |
                  v
          ROUTE COMPARISON
                  |
                  v
       RISK RANKING & INSIGHTS
                  |
                  v
          API RESPONSE
                  |
                  v
       REACT MAP & DASHBOARD
```

### Backend Modules

| Module | Responsibility |
|---|---|
| `routing.py` | Retrieves alternative routes and calculates travel-time profiles. |
| `geo.py` | Calculates distances, samples checkpoints, and processes route geometry. |
| `weather.py` | Retrieves, caches, and processes weather forecast information. |
| `risk.py` | Implements weather thresholds, load rules, risk metrics, and ranking logic. |
| `evaluation.py` | Matches checkpoint arrival times with weather forecasts and evaluates risk. |
| `insights.py` | Generates route explanations, safety fingerprints, and worst stretches. |
| `advisor.py` | Evaluates alternative departure times. |
| `planner.py` | Coordinates the planning process and prepares the API response. |

---

## 6. How SafeHaul Works

The application follows these steps:

1. The user enters the origin, destination, departure time, and load weight.
2. The frontend sends the planning request to the Django backend.
3. The backend retrieves alternative routes using OSRM.
4. Each route is divided into checkpoints.
5. The system estimates the arrival time at every checkpoint.
6. Weather forecasts are retrieved for the corresponding arrival times.
7. Weather conditions are evaluated using the configured risk thresholds.
8. Load-related rules are applied to wind risk.
9. Route metrics and safety explanations are calculated.
10. Routes are ranked based on the assessment priority order.
11. The results are returned to the frontend.
12. The frontend displays route comparisons, checkpoints, weather information, and heatmap visualizations.

---

## 7. Risk Evaluation and Ranking

SafeHaul evaluates three primary weather hazards:

- Wind speed
- Rainfall
- Snowfall

The overall checkpoint risk is determined by the highest of the three evaluated hazard levels, after applying the load-related wind rules.

### Risk Levels

| Level | Description |
|---|---|
| 0 | Low |
| 1 | Moderate |
| 2 | High |
| 3 | Severe |
| 4 | No Travel |

### Route Ranking

Routes are compared using the following priority:

1. Fewest Severe-or-worse miles.
2. Fewest High-risk miles.
3. Lowest average risk.
4. Shortest travel time.

Two additional safety gates are applied:

- Routes containing any No Travel checkpoint cannot be recommended.
- Routes with less than 50% forecast coverage cannot be recommended.

### Important Calculation Rules

- Rainfall includes rain and showers per hour.
- Snowfall is evaluated using hourly snowfall.
- Wind is evaluated using sustained speed or gust speed, depending on the selected mode.
- Missing forecast data is not considered safe.
- Checkpoint ETA is calculated using route travel time and the configurable truck time factor.
- Forecast lookup uses the nearest available hourly forecast.

---

## 8. API Documentation

### Plan Route

`POST /api/plan/`

Accepts route planning information and returns route evaluations.

Example request:

```json
{
  "origin": {
    "label": "Dallas, TX",
    "lat": 32.78,
    "lon": -96.80
  },
  "destination": {
    "label": "Denver, CO",
    "lat": 39.74,
    "lon": -104.98
  },
  "departure": "2026-12-16T14:00:00Z",
  "load_lb": 52000,
  "interval_miles": 25,
  "wind_basis": "sustained"
}
```

### Geocode Location

`GET /api/geocode/?q=`

Returns location suggestions based on the search query.

### Health Check

`GET /api/health/`

Checks whether the backend service is running.

### Response Information

The planning API returns:

- Available routes and route geometry.
- Checkpoint weather information.
- Checkpoint arrival times.
- Risk levels and explanations.
- Route metrics and ranking.
- Recommended route identifier.
- Departure advisor results.
- Load impact comparison.
- Forecast warnings and status information.

---

## 9. Project Structure

```text
SafeHaul/
│
├── backend/
│   ├── planner/
│   │   ├── services/
│   │   │   ├── routing.py
│   │   │   ├── geo.py
│   │   │   ├── weather.py
│   │   │   ├── risk.py
│   │   │   ├── evaluation.py
│   │   │   ├── insights.py
│   │   │   ├── advisor.py
│   │   │   └── planner.py
│   │   └── tests/
│   ├── safehaul/
│   ├── manage.py
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── App.jsx
│   │   ├── api.js
│   │   ├── main.jsx
│   │   └── util.js
│   ├── package.json
│   └── vite.config.js
│
├── Dockerfile
├── .dockerignore
├── .gitignore
└── README.md
```

---

## 10. Installation and Local Setup

### Prerequisites

- Python 3.10 or later.
- Node.js and npm.
- Git.

### Step 1: Clone the repository

```bash
git clone https://github.com/sivaranjani630/SafeHaul-Weather-Route-Planner.git
cd SafeHaul-Weather-Route-Planner
```

### Step 2: Set up the backend

```bash
cd backend

python -m venv .venv
```

Activate the virtual environment.

Windows:

```powershell
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Run database migrations:

```bash
python manage.py migrate
```

Start the backend:

```bash
python manage.py runserver
```

Backend URL:

`http://127.0.0.1:8000/`

### Step 3: Set up the frontend

Open a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Frontend URL:

`http://localhost:5173/`

The Vite development server proxies API requests to the Django backend.

---

## 11. Testing

The backend includes tests for important application logic.

The tests cover:

- Weather risk threshold boundaries.
- Load-related risk rules.
- Route ranking priority.
- No Travel handling.
- Missing forecast handling.
- Checkpoint spacing.
- ETA-based weather lookups.
- Departure advisor calculations.
- Load impact comparisons.

Run the tests using:

```bash
cd backend
python manage.py test planner
```

The end-to-end planning tests use mocked routing and weather services so they can run without external API requests.

---

## 12. Deployment

SafeHaul uses Docker to build and deploy the frontend and backend as a single application.

### Deployment Architecture

1. Docker builds the React frontend using Node.js.
2. Vite generates the production frontend build.
3. Django serves the frontend and API.
4. WhiteNoise handles static files.
5. Gunicorn runs the Django application.

### Hosting Platform

**Render**

Live application:

https://safehaul-weather-route-planner.onrender.com

Source code:

https://github.com/sivaranjani630/SafeHaul-Weather-Route-Planner

### Required Environment Variables

| Variable | Purpose |
|---|---|
| `DJANGO_SECRET_KEY` | Django application secret |
| `DJANGO_DEBUG` | Controls debug mode |
| `DJANGO_ALLOWED_HOSTS` | Configures allowed hostnames |
| `CSRF_TRUSTED_ORIGINS` | Configures trusted origins |
| `OSRM_URL` | Optional custom routing service URL |

---

## 13. Assumptions and Design Decisions

1. The overall checkpoint risk is determined by the highest evaluated weather hazard level.
2. Load-related rules are applied to wind risk.
3. At overlapping threshold boundaries, the higher risk band is selected.
4. Missing weather information is displayed as No Data.
5. A route with a No Travel checkpoint cannot be recommended.
6. A route with less than 50% forecast coverage cannot be recommended.
7. Checkpoint arrival times are estimated using OSRM travel time and a configurable truck time factor.
8. Each checkpoint represents a section of the route for distance-based risk calculations.
9. The public OSRM service uses a car-based routing profile rather than a truck-specific profile.

---

## 14. Limitations

- The public OSRM service uses a car profile and does not account for truck height, weight, or hazardous-material restrictions.
- Public routing services may be rate limited.
- Fewer than three distinct alternative routes may be available for some journeys.
- Weather forecasts have limited geographical resolution and may not capture highly localized conditions.
- Forecast information is available only within the provider's supported forecast period.
- Place search primarily supports cities and towns; exact coordinates can be entered for more precise locations.
- The application is a planning aid and does not replace driver judgment or official road and weather advisories.

---

## 15. Future Improvements

Potential future improvements include:

- Truck-specific routing with height, weight, and road restrictions.
- More detailed weather and road condition integrations.
- Historical weather and route-risk analysis.
- Persistent trip history and saved route comparisons.
- Improved forecasting and risk visualization.

---

## 16. Conclusion

SafeHaul brings route planning, weather forecasting, checkpoint evaluation, and load-related risk analysis into a single application.

By evaluating weather conditions at estimated checkpoint arrival times and explaining how load weight affects route risk, it provides more context for making transportation decisions.

The project demonstrates the integration of React, Django, external APIs, geospatial visualization, risk evaluation, automated testing, Docker, and cloud deployment in a practical full-stack application.
