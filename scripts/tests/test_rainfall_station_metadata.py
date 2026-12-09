from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "validate_rainfall_station_metadata.py"
SPEC = importlib.util.spec_from_file_location("validate_rainfall_station_metadata", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def station(**overrides: str) -> dict[str, str]:
    row = {
        "study_area_id": "bhayli", "station_id": "GSW-PADRA-01",
        "official_station_name": "Padra_1", "district": "Vadodara",
        "latitude": "22.240933", "longitude": "73.085284",
        "elevation_m": "", "elevation_vertical_datum": "",
        "timezone_iana": "Asia/Kolkata", "timestamp_convention": "interval_end",
        "measurement_quantity": "interval_accumulation", "measurement_quantity_description": "",
        "measurement_units": "mm",
        "nominal_sampling_interval_minutes": "60", "accumulation_interval_minutes": "60",
        "missing_value_semantics": "Blank means no observation; not zero rainfall.",
        "negative_value_semantics": "Negative values invalid; provider to confirm sentinel meaning.",
        "duplicate_timestamp_policy": "Provider-confirmed retransmission; original values retained.",
        "counter_reset_policy": "", "quality_flag_definition": "Provider QC code dictionary v1.",
        "sensor_type": "Tipping bucket gauge", "manufacturer_model": "Model-ABC",
        "calibration_history_reference": "Provider calibration register 123",
        "maintenance_history_reference": "Provider maintenance register 123",
        "operating_period_start": "2021-01-01", "operating_period_end": "2025-12-31",
        "station_relocation_history": "No relocation reported.",
        "source_dataset_version": "NWDP download 2026-12-05",
        "source_url": "https://nwdp.nwic.gov.in/dataset/example",
        "citation_terms": "Research citation permitted; redistribution requires approval.",
        "verified_by": "Provider data officer",
        "verified_at": "2026-12-09T10:00:00+05:30",
        "metadata_evidence_reference": "provider-email-2026-12-09",
    }
    row.update(overrides)
    return row


class RainfallStationMetadataTests(unittest.TestCase):
    def test_empty_template_is_not_metadata(self) -> None:
        result = MODULE.validate_rows([])
        self.assertFalse(result["valid"])
        self.assertIn("input contains no station metadata rows; an empty template is not metadata",
                      result["errors"])

    def test_complete_metadata_passes_only_event_review_gate(self) -> None:
        result = MODULE.validate_rows([station()])
        self.assertTrue(result["valid"], result["errors"])
        self.assertTrue(result["records"][0]["metadata_ready_for_event_series_review"])
        self.assertFalse(result["records"][0]["forcing_candidate"])
        self.assertEqual(result["forcing_candidate_count"], 0)

    def test_interval_accumulation_requires_explicit_interval(self) -> None:
        result = MODULE.validate_rows([station(accumulation_interval_minutes="")])
        self.assertFalse(result["valid"])
        self.assertTrue(any("accumulation_interval_minutes" in e for e in result["errors"]))

    def test_cumulative_counter_requires_reset_semantics(self) -> None:
        result = MODULE.validate_rows([
            station(measurement_quantity="cumulative_counter", accumulation_interval_minutes="")
        ])
        self.assertFalse(result["valid"])
        self.assertTrue(any("counter_reset_policy" in e for e in result["errors"]))

    def test_invalid_timezone_is_rejected(self) -> None:
        result = MODULE.validate_rows([station(timezone_iana="Local/Unknown")])
        self.assertFalse(result["valid"])
        self.assertTrue(any("IANA timezone" in e for e in result["errors"]))

    def test_timezone_naive_verification_time_is_rejected(self) -> None:
        result = MODULE.validate_rows([station(verified_at="2026-12-09T10:00:00")])
        self.assertFalse(result["valid"])
        self.assertTrue(any("UTC offset" in e for e in result["errors"]))

    def test_duplicate_station_id_is_scoped_to_study_area(self) -> None:
        result = MODULE.validate_rows([station(), station()])
        self.assertFalse(result["valid"])
        self.assertTrue(any("duplicate station_id" in e for e in result["errors"]))

    def test_savar_and_bhayli_are_separate(self) -> None:
        result = MODULE.validate_rows([
            station(), station(study_area_id="savar", station_id="GSW-PADRA-01")
        ])
        self.assertTrue(result["valid"], result["errors"])
        self.assertEqual(result["metadata_ready_station_count_by_area"]["bhayli"], 1)
        self.assertEqual(result["metadata_ready_station_count_by_area"]["savar"], 1)

    def test_other_measurement_quantity_requires_definition(self) -> None:
        result = MODULE.validate_rows([
            station(measurement_quantity="other", accumulation_interval_minutes="")
        ])
        self.assertFalse(result["valid"])
        self.assertTrue(any("measurement_quantity_description" in e for e in result["errors"]))

    def test_invalid_operating_period_is_rejected(self) -> None:
        result = MODULE.validate_rows([
            station(operating_period_start="2025-01-01", operating_period_end="2024-01-01")
        ])
        self.assertFalse(result["valid"])
        self.assertTrue(any("operating_period_end" in e for e in result["errors"]))

    def test_non_finite_sampling_interval_is_rejected(self) -> None:
        result = MODULE.validate_rows([station(nominal_sampling_interval_minutes="nan")])
        self.assertFalse(result["valid"])
        self.assertTrue(any("nominal_sampling_interval_minutes" in e
                            for e in result["errors"]))

    def test_bad_coordinates_and_accumulation_block_review(self) -> None:
        result = MODULE.validate_rows([
            station(accumulation_interval_minutes="0", latitude="120")
        ])
        self.assertFalse(result["valid"])
        self.assertTrue(any("latitude" in e for e in result["errors"]))
        self.assertTrue(any("must be positive" in e for e in result["errors"]))


if __name__ == "__main__":
    unittest.main()
