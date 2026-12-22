from __future__ import annotations

import csv
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

from main import DatasetError, analyze_readings, heat_index_c, heat_risk, main, read_dataset, write_reports

DATA = """timestamp,site_id,site_type,latitude,longitude,air_temp_c,relative_humidity_pct,surface_temp_c,wind_speed_m_s
2026-06-01T14:00:00+05:30,urban-roof,urban,26.8500,80.9500,38,55,57,1.2
2026-06-01T14:00:00+05:30,rural-reference,rural,26.9000,80.7000,34,45,42,2.0
2026-06-01T15:00:00+05:30,urban-roof,urban,26.8500,80.9500,39,60,59,0.8
2026-06-01T15:00:00+05:30,rural-reference,rural,26.9000,80.7000,35,48,44,1.8
2026-06-01T14:00:00+05:30,urban-street,urban,26.8600,80.9600,40,50,63,0.5
"""


class ThermalTests(unittest.TestCase):
    def test_hot_humid_heat_index_is_finite(self):
        self.assertTrue(38 < heat_index_c(38, 60) < 70)

    def test_mild_heat_index_is_near_air_temperature(self):
        self.assertAlmostEqual(heat_index_c(20, 50), 20, delta=1)

    def test_invalid_humidity_is_rejected(self):
        with self.assertRaises(ValueError):
            heat_index_c(30, 101)

    def test_screening_bands(self):
        self.assertEqual(heat_risk(20), "normal")
        self.assertEqual(heat_risk(30), "caution")
        self.assertEqual(heat_risk(35), "extreme_caution")
        self.assertEqual(heat_risk(45), "danger")
        self.assertEqual(heat_risk(51.7), "extreme_danger")
        self.assertEqual(heat_risk(51.699), "danger")


class DatasetTests(unittest.TestCase):
    def save(self, directory, text=DATA):
        path = Path(directory) / "readings.csv"
        path.write_text(text, encoding="utf-8")
        return path

    def test_valid_data_normalizes_time_to_utc(self):
        with tempfile.TemporaryDirectory() as folder:
            rows = read_dataset(self.save(folder))
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0].timestamp.isoformat(), "2026-06-01T08:30:00+00:00")

    def test_missing_columns_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(DatasetError, "missing required"):
                read_dataset(self.save(folder, "timestamp,site_id\n2026-01-01T00:00:00Z,a\n"))

    def test_timezone_required(self):
        text = DATA.replace("2026-06-01T14:00:00+05:30", "2026-06-01T14:00:00", 1)
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(DatasetError, "timezone"):
                read_dataset(self.save(folder, text))

    def test_duplicate_site_timestamp_rejected(self):
        duplicate = DATA + "2026-06-01T14:00:00+05:30,urban-roof,urban,26.85,80.95,38,55,57,1.2\n"
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(DatasetError, "duplicate reading"):
                read_dataset(self.save(folder, duplicate))

    def test_out_of_range_humidity_rejected(self):
        text = DATA.replace(",38,55,57,1.2", ",38,155,57,1.2", 1)
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(DatasetError, "relative_humidity_pct"):
                read_dataset(self.save(folder, text))

    def test_site_metadata_must_be_stable(self):
        text = DATA.replace("urban-roof,urban,26.8500", "urban-roof,rural,26.8500", 1)
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(DatasetError, "changes site type"):
                read_dataset(self.save(folder, text))


class AnalysisTests(unittest.TestCase):
    def readings(self, folder):
        path = Path(folder) / "readings.csv"
        path.write_text(DATA, encoding="utf-8")
        return read_dataset(path)

    def test_uhi_uses_only_matching_timestamps(self):
        with tempfile.TemporaryDirectory() as folder:
            result = analyze_readings(self.readings(folder))
        self.assertEqual(result["summary"]["uhi_matched_urban_readings"], 3)
        self.assertAlmostEqual(result["summary"]["mean_urban_heat_island_intensity_c"], 4.667, places=3)

    def test_invalid_reference_site_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(DatasetError, "does not exist"):
                analyze_readings(self.readings(folder), "missing")

    def test_reports_written_and_json_parseable(self):
        with tempfile.TemporaryDirectory() as folder:
            result = analyze_readings(self.readings(folder))
            enriched, sites, summary = write_reports(result, Path(folder) / "reports")
            with enriched.open(encoding="utf-8", newline="") as handle:
                self.assertEqual(len(list(csv.DictReader(handle))), 5)
            with sites.open(encoding="utf-8", newline="") as handle:
                self.assertEqual(len(list(csv.DictReader(handle))), 3)
            self.assertEqual(json.loads(summary.read_text())["total_readings"], 5)


class CliTests(unittest.TestCase):
    def test_validate_command_succeeds(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "readings.csv"
            path.write_text(DATA, encoding="utf-8")
            output = StringIO()
            with redirect_stdout(output):
                result = main(["validate", str(path)])
        self.assertEqual(result, 0)
        self.assertIn("5 readings across 3 sites", output.getvalue())

    def test_analyze_command_writes_outputs(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "readings.csv"
            path.write_text(DATA, encoding="utf-8")
            with redirect_stdout(StringIO()):
                result = main(["analyze", str(path), "--output-dir", str(Path(folder) / "out")])
            self.assertTrue((Path(folder) / "out" / "summary.json").exists())
        self.assertEqual(result, 0)

    def test_invalid_input_returns_nonzero(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.csv"
            path.write_text("timestamp,site_id\n", encoding="utf-8")
            error = StringIO()
            with redirect_stderr(error):
                result = main(["validate", str(path)])
        self.assertEqual(result, 2)
        self.assertIn("missing required", error.getvalue())


if __name__ == "__main__":
    unittest.main()
