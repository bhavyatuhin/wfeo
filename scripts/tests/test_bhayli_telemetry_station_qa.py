from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

import pandas as pd

SCRIPT = Path(__file__).resolve().parents[1] / "audit_bhayli_rainfall_quality.py"
SPEC = importlib.util.spec_from_file_location("audit_bhayli_rainfall_quality", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def records(times: list[str], values: list[object]) -> pd.DataFrame:
    return pd.DataFrame({
        "Data Acquisition Time": times,
        "Telemetry Hourly Rainfall (mm)": values,
    })


class BhayliTelemetryStationQATests(unittest.TestCase):
    def test_duplicate_values_are_flagged_not_median_reduced(self) -> None:
        result = MODULE.audit_station_group(records(
            ["01-07-2024 01:00", "01-07-2024 01:00", "01-07-2024 02:00"],
            [4.0, 18.0, 2.0],
        ))
        self.assertEqual(result["duplicate_timestamp_rows"], 2)
        self.assertEqual(result["duplicate_timestamp_groups_with_conflicts"], 1)
        self.assertIn("duplicate_timestamps", result["blockers"])
        self.assertIn("conflicting_duplicate_values", result["blockers"])

    def test_same_value_duplicate_is_still_a_duplicate(self) -> None:
        result = MODULE.audit_station_group(records(
            ["01-07-2024 01:00", "01-07-2024 01:00", "01-07-2024 02:00"],
            [4.0, 4.0, 2.0],
        ))
        self.assertEqual(result["duplicate_timestamp_rows"], 2)
        self.assertEqual(result["duplicate_timestamp_groups_with_conflicts"], 0)

    def test_irregular_cadence_is_not_assumed_hourly(self) -> None:
        result = MODULE.audit_station_group(records(
            ["01-07-2024 01:00", "01-07-2024 01:15", "01-07-2024 02:00"],
            [4.0, 3.0, 2.0],
        ))
        self.assertEqual(result["median_observed_timestamp_interval_minutes"], 30.0)
        self.assertIn("record_cadence_not_verified_as_hourly", result["blockers"])
        self.assertIsNone(result["unique_timestamp_hourly_slot_coverage_pct"])
        self.assertEqual(
            result["hourly_coverage_status"], "not_calculated_cadence_not_verified"
        )

    def test_negative_missing_and_extreme_values_are_separate_flags(self) -> None:
        result = MODULE.audit_station_group(records(
            ["01-07-2024 01:00", "01-07-2024 02:00", "01-07-2024 03:00"],
            [-1.0, None, 150.0],
        ))
        self.assertEqual(result["negative_rainfall_values"], 1)
        self.assertEqual(result["missing_rainfall_values"], 1)
        self.assertEqual(result["records_over_100mm_review_threshold"], 1)
        self.assertEqual(result["maximum_recorded_value_mm"], 150.0)

    def test_does_not_infer_timezone_or_accumulation_semantics(self) -> None:
        result = MODULE.audit_station_group(records(
            ["01-07-2024 01:00", "01-07-2024 02:00"],
            [4.0, 2.0],
        ))
        self.assertEqual(result["timezone_status"],
                         "unknown_provider_confirmation_required")
        self.assertEqual(result["accumulation_semantics_status"],
                         "unknown_provider_confirmation_required")

    def test_station_label_with_multiple_coordinates_is_flagged_not_merged(
        self,
    ) -> None:
        data = records(
            ["01-07-2024 01:00", "01-07-2024 01:00"],
            [4.0, 9.0],
        )
        data["Station"] = ["Padra_1", " padra_1 "]
        data["District"] = ["Vadodara", "vadodara"]
        data["Latitude"] = [22.240933, 22.241500]
        data["Longitude"] = [73.085284, 73.085900]
        data["source_file"] = ["old.csv", "new.csv"]

        review = MODULE.build_station_identity_review(data)
        location_audit = MODULE.build_station_audit(data)

        self.assertEqual(len(review), 1)
        self.assertEqual(review.iloc[0]["station"], "Padra_1")
        self.assertEqual(review.iloc[0]["district"], "Vadodara")
        self.assertEqual(review.iloc[0]["location_variant_count"], 2)
        self.assertEqual(len(location_audit), 2)
        self.assertEqual(
            review.iloc[0]["source_files"], '["new.csv", "old.csv"]'
        )

    def test_station_identity_review_ignores_single_location(self) -> None:
        data = records(["01-07-2024 01:00"], [4.0])
        data["Station"] = "Padra_1"
        data["District"] = "Vadodara"
        data["Latitude"] = 22.240933
        data["Longitude"] = 73.085284
        data["source_file"] = "one.csv"

        review = MODULE.build_station_identity_review(data)
        self.assertEqual(len(review), 0)
        self.assertEqual(
            list(review.columns),
            [
                "station", "district", "location_variant_count",
                "coordinate_variants", "source_files",
            ],
        )

    def test_station_groups_merge_across_source_files_for_duplicate_detection(self) -> None:
        data = records(
            ["01-07-2024 01:00", "01-07-2024 01:00"],
            [4.0, 9.0],
        )
        data["Station"] = "Padra_1"
        data["District"] = "Vadodara"
        data["Latitude"] = 22.24
        data["Longitude"] = 73.08
        data["source_file"] = ["old.csv", "new.csv"]
        result = MODULE.build_station_audit(data)
        self.assertEqual(len(result), 1)
        self.assertEqual(result.iloc[0]["duplicate_timestamp_rows"], 2)
        self.assertEqual(result.iloc[0]["source_files"], ["new.csv", "old.csv"])


if __name__ == "__main__":
    unittest.main()
