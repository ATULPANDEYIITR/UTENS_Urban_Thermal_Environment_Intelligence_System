from __future__ import annotations

import math
import unittest

from api.spatial import interpolate_heat_surface


class SpatialInterpolationTests(unittest.TestCase):
    def setUp(self):
        self.samples = [
            {
                "sensor_id": "urban-a",
                "latitude": 26.850,
                "longitude": 80.950,
                "heat_index_c": 48.0,
            },
            {
                "sensor_id": "urban-b",
                "latitude": 26.860,
                "longitude": 80.965,
                "heat_index_c": 52.0,
            },
            {
                "sensor_id": "urban-c",
                "latitude": 26.840,
                "longitude": 80.940,
                "heat_index_c": 44.0,
            },
        ]

    def test_builds_finite_bounded_grid(self):
        result = interpolate_heat_surface(self.samples, resolution=6, power=2.0)
        grid = result["grid_heat_index_c"]
        self.assertEqual(result["resolution"], 6)
        self.assertEqual(len(grid), 6)
        self.assertTrue(all(len(row) == 6 for row in grid))
        values = [value for row in grid for value in row]
        self.assertTrue(all(math.isfinite(value) for value in values))
        self.assertLessEqual(min(values), max(values))
        self.assertGreaterEqual(min(values), 44.0)
        self.assertLessEqual(max(values), 52.0)

    def test_grid_bounds_include_all_source_points(self):
        result = interpolate_heat_surface(self.samples, resolution=8)
        bounds = result["bounds"]
        for sample in self.samples:
            self.assertLessEqual(bounds["min_latitude"], sample["latitude"])
            self.assertGreaterEqual(bounds["max_latitude"], sample["latitude"])
            self.assertLessEqual(bounds["min_longitude"], sample["longitude"])
            self.assertGreaterEqual(bounds["max_longitude"], sample["longitude"])

    def test_requires_at_least_three_sensor_samples(self):
        with self.assertRaisesRegex(ValueError, "three sensor samples"):
            interpolate_heat_surface(self.samples[:2])

    def test_rejects_invalid_coordinates(self):
        samples = [dict(sample) for sample in self.samples]
        samples[0]["latitude"] = 91
        with self.assertRaisesRegex(ValueError, "finite coordinates"):
            interpolate_heat_surface(samples)

    def test_rejects_non_finite_heat_index(self):
        samples = [dict(sample) for sample in self.samples]
        samples[0]["heat_index_c"] = float("nan")
        with self.assertRaisesRegex(ValueError, "finite coordinates"):
            interpolate_heat_surface(samples)

    def test_rejects_out_of_range_resolution_and_power(self):
        with self.assertRaisesRegex(ValueError, "resolution"):
            interpolate_heat_surface(self.samples, resolution=41)
        with self.assertRaisesRegex(ValueError, "IDW power"):
            interpolate_heat_surface(self.samples, power=0.5)


if __name__ == "__main__":
    unittest.main()
