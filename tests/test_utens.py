from __future__ import annotations

import csv
import hashlib
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

from main import (
    DatasetError,
    analyze_readings,
    heat_index_c,
    heat_risk,
    main,
    read_dataset,
    write_reports,
)

DATA = """timestamp,site_id,site_type,latitude,longitude,air_temp_c,relative_humidity_pct,surface_temp_c,wind_speed_m_s
2026-06-01T14:00:00+05:30,urban-roof,urban,26.8500,80.9500,38,55,57,1.2
2026-06-01T14:00:00+05:30,rural-reference,rural,26.9000,80.7000,34,45,42,2.0
2026-06-01T15:00:00+05:30,urban-roof,urban,26.8500,80.9500,39,60,59,0.8
2026-06-01T15:00:00+05:30,rural-reference,rural,26.9000,80.7000,35,48,44,1.8
2026-06-01T14:00:00+05:30,urban-street,urban,26.8600,80.9600,40,50,63,0.5
"""


class ThermalTests(unittest.TestCase):
    def test_hot_humid_heat_index_is_finite(self):
        value = heat_index_c(38, 60)
        self.assertTrue(38 < value < 70)

    def test_mild_heat_index_is_near_air_temperature(self):
        self.assertAlmostEqual(heat_index_c(20, 50), 20, delta=1)

    def test_invalid_humidity_is_rejected(self):
        with self.assertRaises(ValueError):
            heat_index_c(30, 101)

    def test_non_finite_air_temperature_is_rejected(self):
        with self.assertRaises(ValueError):
            heat_index_c(float("nan"), 50)

    def test_screening_bands(self):
        self.assertEqual(heat_risk(20), "normal")
        self.assertEqual(heat_risk(30), "caution")
        self.assertEqual(heat_risk(35), "extreme_caution")
        self.assertEqual(heat_risk(45), "danger")
        self.assertEqual(heat_risk(51.7), "extreme_danger")
        self.assertEqual(heat_risk(51.699), "danger")

    def test_non_finite_heat_index_band_input_is_rejected(self):
        with self.assertRaises(ValueError):
            heat_risk(float("nan"))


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

    def test_non_finite_measurement_rejected(self):
        text = DATA.replace(",38,55,57,1.2", ",inf,55,57,1.2", 1)
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(DatasetError, "must be finite"):
                read_dataset(self.save(folder, text))

    def test_site_metadata_must_be_stable(self):
        text = DATA.replace("urban-roof,urban,26.8500", "urban-roof,rural,26.8500", 1)
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(DatasetError, "changes site type"):
                read_dataset(self.save(folder, text))

    def test_duplicate_header_names_case_insensitive(self):
        text = DATA.replace(
            "timestamp,site_id,site_type",
            "timestamp,site_id,SITE_ID",
            1,
        )
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(DatasetError, "duplicate column"):
                read_dataset(self.save(folder, text))

    def test_row_with_extra_values_is_rejected(self):
        text = DATA + "2026-06-01T16:00:00Z,extra,urban,26,80,30,50,20,1,unexpected\n"
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(DatasetError, "more values"):
                read_dataset(self.save(folder, text))

    def test_malformed_csv_has_actionable_error(self):
        text = DATA.splitlines()[0] + '\n"2026-06-01T14:00:00Z,broken'
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(DatasetError, "malformed CSV"):
                read_dataset(self.save(folder, text))

    def test_empty_dataset_is_rejected(self):
        text = DATA.splitlines()[0] + "\n"
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(DatasetError, "no readings"):
                read_dataset(self.save(folder, text))

    def test_optional_measurements_can_be_blank(self):
        text = DATA.replace(",38,55,57,1.2", ",38,55,,", 1)
        with tempfile.TemporaryDirectory() as folder:
            rows = read_dataset(self.save(folder, text))
        self.assertIsNone(rows[0].surface_temp_c)
        self.assertIsNone(rows[0].wind_speed_m_s)


class AnalysisTests(unittest.TestCase):
    def readings(self, folder):
        path = Path(folder) / "readings.csv"
        path.write_text(DATA, encoding="utf-8")
        return read_dataset(path)

    def test_uhi_uses_only_matching_timestamps(self):
        with tempfile.TemporaryDirectory() as folder:
            result = analyze_readings(self.readings(folder))
        summary = result["summary"]
        self.assertEqual(summary["uhi_matched_urban_readings"], 3)
        self.assertEqual(summary["uhi_unmatched_urban_readings"], 0)
        self.assertEqual(summary["uhi_matching_timestamp_count"], 2)
        self.assertEqual(summary["uhi_matching_coverage_pct"], 100.0)
        self.assertAlmostEqual(summary["mean_urban_heat_island_intensity_c"], 4.667, places=3)

    def test_invalid_reference_site_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(DatasetError, "does not exist"):
                analyze_readings(self.readings(folder), "missing")

    def test_urban_site_cannot_be_used_as_reference(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(DatasetError, "must have site_type"):
                analyze_readings(self.readings(folder), "urban-roof")

    def test_blank_reference_site_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(DatasetError, "must not be empty"):
                analyze_readings(self.readings(folder), "  ")

    def test_no_matching_reference_returns_zero_coverage(self):
        text = DATA.replace("rural", "suburban")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "readings.csv"
            path.write_text(text, encoding="utf-8")
            result = analyze_readings(read_dataset(path))
        summary = result["summary"]
        self.assertIsNone(summary["mean_urban_heat_island_intensity_c"])
        self.assertEqual(summary["uhi_unmatched_urban_readings"], 3)
        self.assertEqual(summary["uhi_matching_coverage_pct"], 0.0)

    def test_explicit_rural_reference_is_recorded(self):
        with tempfile.TemporaryDirectory() as folder:
            result = analyze_readings(self.readings(folder), "rural-reference")
        summary = result["summary"]
        self.assertEqual(summary["reference_mode"], "explicit_site")
        self.assertEqual(summary["reference_site_ids"], ["rural-reference"])

    def test_reports_written_and_json_parseable(self):
        with tempfile.TemporaryDirectory() as folder:
            result = analyze_readings(self.readings(folder))
            enriched, sites, summary = write_reports(result, Path(folder) / "reports")
            with enriched.open(encoding="utf-8", newline="") as handle:
                self.assertEqual(len(list(csv.DictReader(handle))), 5)
            with sites.open(encoding="utf-8", newline="") as handle:
                self.assertEqual(len(list(csv.DictReader(handle))), 3)
            parsed = json.loads(summary.read_text(encoding="utf-8"))
            self.assertEqual(parsed["total_readings"], 5)
            self.assertEqual(parsed["analysis_version"], "2.2.0")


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
            output = StringIO()
            with redirect_stdout(output):
                result = main(["analyze", str(path), "--output-dir", str(Path(folder) / "out")])
            summary_path = Path(folder) / "out" / "summary.json"
            self.assertTrue(summary_path.exists())
            summary = json.loads(summary_path.read_text(encoding="utf-8"))
            input_bytes = path.read_bytes()
        self.assertEqual(result, 0)
        self.assertIn("100.0% of urban readings matched", output.getvalue())
        self.assertEqual(summary["input_sha256"], hashlib.sha256(input_bytes).hexdigest())
        self.assertEqual(summary["input_size_bytes"], len(input_bytes))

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
