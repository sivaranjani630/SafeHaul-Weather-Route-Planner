import unittest

from planner.services import geo


class GeoTests(unittest.TestCase):
    def test_checkpoints_every_interval_and_destination(self):
        self.assertEqual(geo.checkpoint_miles(100, 25), [0, 25, 50, 75, 100])
        self.assertEqual(geo.checkpoint_miles(110, 50), [0, 50, 100, 110])
        self.assertEqual(geo.checkpoint_miles(100.4, 25), [0, 25, 50, 75, 100])

    def test_stretches_tile_the_route(self):
        pos = geo.checkpoint_miles(137, 25)
        st = geo.stretches(pos, 137)
        self.assertAlmostEqual(sum(hi - lo for lo, hi in st), 137)
        for (_, hi), (lo, _) in zip(st, st[1:]):
            self.assertAlmostEqual(hi, lo)

    def test_point_at_mile_and_cumulative_scaling(self):
        coords = [[-97.0, 32.0], [-97.0, 33.0], [-97.0, 34.0]]
        cum = geo.cumulative_miles(coords, total_miles=140.0)
        self.assertAlmostEqual(cum[-1], 140.0)
        lat, lon = geo.point_at_mile(coords, cum, 70.0)
        self.assertAlmostEqual(lat, 33.0, places=3)
        self.assertAlmostEqual(lon, -97.0)

    def test_downsample_keeps_endpoints(self):
        coords = [[-97 + i * 0.001, 32 + i * 0.001] for i in range(5000)]
        cum = geo.cumulative_miles(coords)
        pts, pcum = geo.downsample(coords, cum, 500)
        self.assertLessEqual(len(pts), 501)
        self.assertEqual(pts[0], [32.0, -97.0])
        self.assertAlmostEqual(pcum[-1], cum[-1])
        i0, i1 = geo.segment_indices(pcum, 10, 20)
        self.assertLess(i0, i1)


if __name__ == "__main__":
    unittest.main()
