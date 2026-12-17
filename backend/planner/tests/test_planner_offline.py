"""End-to-end plan with fake routing + fake weather (no network)."""
import unittest
from datetime import datetime, timezone
from unittest import mock

from planner.services import geo, planner, weather
from planner.services.routing import RouteOption


def straight_route(lat_offset, miles, hours, via):
    n = 200
    coords = [[-97.0 + i * 0.01, 32.0 + lat_offset + i * 0.0] for i in range(n)]
    cum = geo.cumulative_miles(coords, miles)
    return RouteOption(coords, cum, miles, hours * 3600, [0.0, miles], [0.0, hours * 3600], via, "osrm-alternative")


def uniform_series(hours, wind=10.0, rain=0.0, snow=0.0, gust=None):
    s = weather.Series(hours)
    s.wind = [wind] * hours
    s.gust = [gust if gust is not None else wind + 5] * hours
    s.rain = [rain] * hours
    s.snow = [snow] * hours
    return s


class OfflinePlanTests(unittest.TestCase):
    def setUp(self):
        self.departure = datetime(2030, 1, 1, 8, 20, tzinfo=timezone.utc)
        self.opts = [
            straight_route(0.0, 100, 2.0, "I 35"),    # A: fastest
            straight_route(0.2, 120, 2.5, "US 77"),   # B
            straight_route(0.4, 140, 3.0, "I 45"),    # C
        ]

    def run_plan(self, series_by_lat, load=50_000, basis="sustained"):
        def fake_fetch(points, base_hour, hours):
            out = {}
            for p in points:
                out[p] = series_by_lat(p, hours)
            return out, []

        with mock.patch.object(planner.routing, "fetch_routes", return_value=(self.opts, [])), \
             mock.patch.object(planner.weather, "fetch_series", side_effect=fake_fetch):
            return planner.plan_trip(
                origin={"lat": 32.0, "lon": -97.0}, destination={"lat": 32.0, "lon": -95.0},
                departure=self.departure, load_lb=load, interval_miles=25, wind_basis=basis)

    def test_heavy_load_makes_windy_fast_route_lose(self):
        # Route A corridor has 40 mph wind: High for a light truck, Severe at 50,000 lb.
        def series(p, hours):
            return uniform_series(hours, wind=40.0 if p[0] < 32.1 else 10.0)

        result = self.run_plan(series, load=50_000)
        self.assertEqual(result["meta"]["status"], "ok")
        self.assertNotEqual(result["recommended_route_id"], "A")
        a = next(r for r in result["routes"] if r["id"] == "A")
        self.assertGreater(a["metrics"]["severe_miles"], 0)
        self.assertGreater(a["metrics"]["load_penalty_miles"], 0)

        light = self.run_plan(series, load=20_000)
        la = next(r for r in light["routes"] if r["id"] == "A")
        self.assertEqual(la["metrics"]["severe_miles"], 0)
        self.assertEqual(light["recommended_route_id"], "B" if la["metrics"]["high_miles"] else "A")

    def test_no_travel_everywhere_means_no_recommendation(self):
        result = self.run_plan(lambda p, h: uniform_series(h, wind=60.0))
        self.assertIsNone(result["recommended_route_id"])
        self.assertEqual(result["meta"]["status"], "no_safe_route")
        self.assertTrue(all(r["unsuitable"] for r in result["routes"]))
        self.assertIn("No safe route", result["meta"]["message"])

    def test_missing_forecast_is_flagged_not_safe(self):
        result = self.run_plan(lambda p, h: None)
        self.assertIsNone(result["recommended_route_id"])
        self.assertEqual(result["meta"]["status"], "insufficient_data")
        cp = result["routes"][0]["checkpoints"][0]
        self.assertEqual(cp["level"], -1)
        self.assertIsNone(cp["wind"])

    def test_checkpoints_use_eta_and_interval(self):
        result = self.run_plan(lambda p, h: uniform_series(h))
        a = next(r for r in result["routes"] if r["id"] == "A")
        miles = [c["mile"] for c in a["checkpoints"]]
        self.assertEqual(miles, [0, 25, 50, 75, 100])
        self.assertEqual(a["checkpoints"][0]["eta"], "2030-01-01T08:20:00Z")
        self.assertEqual(a["checkpoints"][2]["eta"], "2030-01-01T09:20:00Z")  # half-way = +1 h on a 2 h route
        self.assertEqual(len(a["checkpoints"][0]["hl"]), 49)

    def test_gust_basis_is_more_conservative(self):
        sustained = self.run_plan(lambda p, h: uniform_series(h, wind=30.0, gust=50.0), load=10_000)
        gust = self.run_plan(lambda p, h: uniform_series(h, wind=30.0, gust=50.0), load=10_000, basis="gust")
        self.assertEqual(sustained["routes"][0]["metrics"]["severe_miles"], 0)
        self.assertGreater(gust["routes"][0]["metrics"]["severe_miles"], 0)

    def test_departure_advisor_only_suggests_waiting_when_forecast_improves(self):
        def stormy_then_calm(p, hours):
            s = uniform_series(hours, wind=10.0)
            for i in range(0, 6):  # first six hours are stormy everywhere
                s.wind[i] = 50.0
            return s

        result = self.run_plan(stormy_then_calm, load=10_000)
        rec = result["advisor"]["recommendation"]
        self.assertIn(rec["kind"], ("wait", "window"))
        self.assertGreater(rec["offset_h"], 0)

        calm = self.run_plan(lambda p, h: uniform_series(h), load=10_000)
        self.assertEqual(calm["advisor"]["recommendation"]["kind"], "go")

    def test_load_matrix_has_three_bands_and_flags_current(self):
        result = self.run_plan(lambda p, h: uniform_series(h, wind=40.0), load=35_000)
        bands = result["load_matrix"]
        self.assertEqual(len(bands), 3)
        self.assertEqual([b["is_current"] for b in bands], [False, True, False])
        self.assertEqual(bands[2]["routes"]["A"]["severe_miles"], 100)  # 40 mph + >40k lb => Severe
        self.assertEqual(bands[0]["routes"]["A"]["severe_miles"], 0)


if __name__ == "__main__":
    unittest.main()
