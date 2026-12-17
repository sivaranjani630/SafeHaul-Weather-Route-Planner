import unittest

from planner.services import risk
from planner.services.risk import HIGH, LOW, MODERATE, NO_TRAVEL, SEVERE


class ThresholdTests(unittest.TestCase):
    def test_wind_bands(self):
        cases = [(0, LOW), (24.9, LOW), (25, MODERATE), (34.9, MODERATE), (35, HIGH), (44.9, HIGH),
                 (45, SEVERE), (54.9, SEVERE), (55, NO_TRAVEL), (80, NO_TRAVEL)]
        for mph, expected in cases:
            self.assertEqual(risk.classify_wind(mph), expected, mph)

    def test_rain_bands(self):
        cases = [(0, LOW), (0.099, LOW), (0.10, MODERATE), (0.25, HIGH), (0.50, SEVERE),
                 (1.00, SEVERE), (1.01, NO_TRAVEL)]
        for v, expected in cases:
            self.assertEqual(risk.classify_rain(v), expected, v)

    def test_snow_bands(self):
        cases = [(0.4, LOW), (0.5, MODERATE), (1.0, HIGH), (2.0, SEVERE), (3.0, SEVERE), (3.01, NO_TRAVEL)]
        for v, expected in cases:
            self.assertEqual(risk.classify_snow(v), expected, v)


class LoadRuleTests(unittest.TestCase):
    def test_wind_55_is_no_travel_for_any_load(self):
        self.assertEqual(risk.classify_checkpoint(55, 0, 0, 0).level, NO_TRAVEL)

    def test_45_to_54_wind_heavy_load_is_no_travel(self):
        self.assertEqual(risk.classify_checkpoint(50, 0, 0, 30_001).level, NO_TRAVEL)
        self.assertEqual(risk.classify_checkpoint(50, 0, 0, 30_000).level, SEVERE)  # rule is strictly "> 30,000"

    def test_35_to_44_wind_very_heavy_load_is_severe(self):
        r = risk.classify_checkpoint(40, 0, 0, 40_001)
        self.assertEqual(r.level, SEVERE)
        self.assertTrue(r.load_driven)
        self.assertEqual(risk.classify_checkpoint(40, 0, 0, 40_000).level, HIGH)

    def test_overall_is_highest_hazard(self):
        r = risk.classify_checkpoint(10, 0.6, 0.6, 10_000)
        self.assertEqual((r.level, r.rain, r.snow, r.wind), (SEVERE, SEVERE, MODERATE, LOW))

    def test_load_rule_does_not_lower_a_worse_rain_level(self):
        self.assertEqual(risk.classify_checkpoint(40, 1.5, 0, 50_000).level, NO_TRAVEL)

    def test_missing_data_is_unknown_not_safe(self):
        self.assertIsNone(risk.classify_sample(None, 10_000))


class MetricsAndRankingTests(unittest.TestCase):
    def metrics(self, miles, levels):
        m = risk.route_metrics(miles, levels)
        return m

    def key(self, miles, levels, minutes):
        return risk.rank_key(self.metrics(miles, levels), minutes * 60)

    def test_weighted_metrics(self):
        m = risk.route_metrics([10, 10, 20, 10], [0, 2, 3, 4])
        self.assertEqual(m["severe_miles"], 30)
        self.assertEqual(m["high_miles"], 10)
        self.assertAlmostEqual(m["avg_risk"], (0 + 20 + 60 + 40) / 50)

    def test_unknown_miles_are_tracked_separately(self):
        m = risk.route_metrics([10, 10], [0, None])
        self.assertEqual(m["unknown_miles"], 10)
        self.assertAlmostEqual(m["coverage"], 0.5)

    def test_fewest_severe_miles_beats_faster_route(self):
        fast_but_severe = self.key([100], [3], 60)
        slow_but_calm = self.key([100], [1], 120)
        self.assertLess(slow_but_calm, fast_but_severe)

    def test_high_miles_break_severe_ties(self):
        self.assertLess(self.key([50, 50], [0, 0], 90), self.key([50, 50], [2, 0], 60))

    def test_avg_risk_then_time(self):
        a = self.key([50, 50], [1, 0], 90)
        b = self.key([50, 50], [1, 1], 60)
        self.assertLess(a, b)
        self.assertLess(self.key([100], [0], 60), self.key([100], [0], 61))

    def test_no_travel_route_ranks_last_even_if_otherwise_better(self):
        unsuitable = self.key([100, 1], [0, 4], 30)
        suitable = self.key([100, 1], [3, 3], 300)
        self.assertLess(suitable, unsuitable)

    def test_all_unsuitable_gives_no_recommendation(self):
        ms = {}
        for rid, levels in {"A": [4], "B": [4]}.items():
            m = risk.route_metrics([10], levels)
            m["key"] = risk.rank_key(m, 600)
            ms[rid] = m
        self.assertEqual(risk.pick_best(ms), (None, "no_safe_route"))

    def test_route_without_forecast_is_not_recommended(self):
        m = risk.route_metrics([10], [None])
        m["key"] = risk.rank_key(m, 600)
        self.assertEqual(risk.pick_best({"A": m}), (None, "insufficient_data"))


if __name__ == "__main__":
    unittest.main()
