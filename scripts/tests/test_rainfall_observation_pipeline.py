from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "rainfall_observation_pipeline.py"
SPEC = importlib.util.spec_from_file_location("rainfall_observation_pipeline", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def row(index: int, **overrides: str) -> dict[str, str]:
    value = {
        "rainfall_observation_id": f"rain-{index}",
        "event_id": "event-2023-01",
        "study_area_id": "savar",
        "station_or_cell_id": "BMD-STATION-01",
        "observed_at": "2023-10-06T12:00:00+06:00",
        "period_start": "2023-10-06T11:00:00+06:00",
        "period_end": "2023-10-06T12:00:00+06:00",
        "latitude": "23.85",
        "longitude": "90.26",
        "rainfall_mm": "12.5",
        "measurement_type": "point_gauge",
        "spatial_support_type": "station_point",
        "spatial_resolution_km": "0",
        "source_product": "BMD hourly station rainfall",
        "source_version": "original-download-2026-12-09",
        "evidence_class": "agency_gauge_record",
        "quality_status": "good",
        "source_id": "bmd-request-001",
        "source_url": "https://dataportal.bmd.gov.bd/",
    }
    value.update(overrides)
    return value


class RainfallObservationValidationTests(unittest.TestCase):
    def test_rejects_empty_template_as_observation_dataset(self) -> None:
        result = MODULE.validate_rows([])
        self.assertFalse(result["valid"])
        self.assertIn("input contains no observation rows; an empty template is not a dataset",
                      result["errors"])

    def test_accepts_timezone_aware_station_record(self) -> None:
        result = MODULE.validate_rows([row(1)])
        self.assertTrue(result["valid"], result["errors"])
        self.assertEqual(result["verified_gauge_station_count_by_area"]["savar"], 1)
        self.assertEqual(result["records"][0]["timestamps_utc"]["period_start"],
                         "2023-10-06T05:00:00+00:00")

    def test_rejects_timezone_naive_timestamp(self) -> None:
        result = MODULE.validate_rows([row(1, observed_at="2023-10-06T12:00:00")])
        self.assertFalse(result["valid"])
        self.assertTrue(any("UTC offset" in error for error in result["errors"]))

    def test_rejects_negative_rainfall(self) -> None:
        result = MODULE.validate_rows([row(1, rainfall_mm="-0.1")])
        self.assertFalse(result["valid"])
        self.assertTrue(any("rainfall_mm must be >= 0" in error for error in result["errors"]))

    def test_rejects_nonpositive_accumulation_period(self) -> None:
        result = MODULE.validate_rows([row(
            1, period_start="2023-10-06T12:00:00+06:00",
            period_end="2023-10-06T11:00:00+06:00",
        )])
        self.assertFalse(result["valid"])
        self.assertTrue(any("period_end must be later" in error for error in result["errors"]))

    def test_rejects_grid_data_without_native_resolution(self) -> None:
        result = MODULE.validate_rows([row(
            1, measurement_type="satellite_grid_cell",
            spatial_support_type="grid_cell", spatial_resolution_km="",
            evidence_class="satellite_estimate",
        )])
        self.assertFalse(result["valid"])
        self.assertTrue(any("requires positive spatial_resolution_km" in error for error in result["errors"]))

    def test_rejects_evidence_support_mismatch(self) -> None:
        result = MODULE.validate_rows([row(1, evidence_class="satellite_estimate")])
        self.assertFalse(result["valid"])
        self.assertTrue(any("incompatible" in error for error in result["errors"]))

    def test_rejects_duplicate_observation_ids(self) -> None:
        result = MODULE.validate_rows([row(1), row(1)])
        self.assertFalse(result["valid"])
        self.assertTrue(any("duplicate rainfall_observation_id" in error for error in result["errors"]))

    def test_does_not_treat_media_as_a_gauge(self) -> None:
        result = MODULE.validate_rows([row(
            1, station_or_cell_id="regional-report",
            measurement_type="media_report", spatial_support_type="regional_report",
            spatial_resolution_km="", evidence_class="media_reported",
            quality_status="unverified",
        )])
        self.assertTrue(result["valid"], result["errors"])
        self.assertEqual(result["verified_gauge_station_count_by_area"]["savar"], 0)
        self.assertIn("Media-reported rainfall is contextual evidence, not a gauge observation.",
                      result["warnings"])

    def test_keeps_study_areas_separate(self) -> None:
        result = MODULE.validate_rows([row(1), row(
            2, study_area_id="bhayli", station_or_cell_id="VMC-RAIN-01",
            latitude="22.29", longitude="73.12",
        )])
        self.assertTrue(result["valid"], result["errors"])
        self.assertEqual(result["verified_gauge_station_count_by_area"]["savar"], 1)
        self.assertEqual(result["verified_gauge_station_count_by_area"]["bhayli"], 1)


if __name__ == "__main__":
    unittest.main()
