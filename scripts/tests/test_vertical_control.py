from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "validate_vertical_control.py"
SPEC = importlib.util.spec_from_file_location("validate_vertical_control", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def point(**overrides: str) -> dict[str, str]:
    row = {
        "control_point_id": "BHAYLI-BM-001",
        "study_area_id": "bhayli",
        "point_type": "official_benchmark",
        "longitude": "73.12697",
        "latitude": "22.29052",
        "source_crs": "EPSG:4326",
        "elevation_m": "38.25",
        "vertical_datum": "Official datum as stated by provider",
        "benchmark_authority": "Responsible survey authority",
        "benchmark_identifier": "BM-001",
        "survey_method": "Differential levelling",
        "horizontal_accuracy_m": "0.02",
        "vertical_accuracy_m": "0.005",
        "survey_equipment": "Digital level",
        "equipment_calibration_reference": "Calibration certificate CAL-001",
        "survey_operator": "Qualified survey team",
        "observed_at_utc": "2026-12-09T04:00:00Z",
        "source_evidence_class": "field_surveyed",
        "source_document": "signed-control-survey.pdf",
        "source_url": "",
        "source_sha256": "a" * 64,
        "reviewed_by": "Independent reviewer",
        "reviewed_at_utc": "2026-12-09T05:00:00+00:00",
        "control_status": "verified",
        "notes": "",
    }
    row.update(overrides)
    return row


class VerticalControlTests(unittest.TestCase):
    def test_verified_control_requires_full_provenance(self) -> None:
        result = MODULE.validate_rows([point()])
        self.assertTrue(result["valid"], result["errors"])
        self.assertEqual(result["verified_control_count_by_area"]["bhayli"], 1)
        self.assertTrue(result["records"][0]["verified_control"])
        self.assertEqual(result["datum_transforms_performed"], 0)

    def test_provisional_point_is_not_verified_control(self) -> None:
        result = MODULE.validate_rows([point(control_status="provisional")])
        self.assertTrue(result["valid"], result["errors"])
        self.assertEqual(result["verified_control_count_by_area"]["bhayli"], 0)
        self.assertFalse(result["records"][0]["verified_control"])

    def test_verified_point_requires_second_review_and_checksum(self) -> None:
        result = MODULE.validate_rows([point(reviewed_by="", source_sha256="")])
        self.assertFalse(result["valid"])
        self.assertTrue(any("reviewed_by" in e for e in result["errors"]))
        self.assertTrue(any("source_sha256" in e for e in result["errors"]))

    def test_vertical_datum_is_mandatory(self) -> None:
        result = MODULE.validate_rows([point(vertical_datum="")])
        self.assertFalse(result["valid"])
        self.assertTrue(any("vertical_datum" in e for e in result["errors"]))

    def test_non_utc_time_is_rejected(self) -> None:
        result = MODULE.validate_rows([point(observed_at_utc="2026-12-09T10:00:00+05:30")])
        self.assertFalse(result["valid"])
        self.assertTrue(any("must be expressed in UTC" in e for e in result["errors"]))

    def test_non_finite_accuracy_is_rejected(self) -> None:
        result = MODULE.validate_rows([point(vertical_accuracy_m="nan")])
        self.assertFalse(result["valid"])
        self.assertTrue(any("vertical_accuracy_m" in e for e in result["errors"]))

    def test_duplicate_point_id_is_scoped_to_study_area(self) -> None:
        result = MODULE.validate_rows([point(), point()])
        self.assertFalse(result["valid"])
        self.assertTrue(any("duplicate control_point_id" in e for e in result["errors"]))

    def test_savar_and_bhayli_control_networks_are_separate(self) -> None:
        result = MODULE.validate_rows([
            point(),
            point(study_area_id="savar", control_point_id="BHAYLI-BM-001"),
        ])
        self.assertTrue(result["valid"], result["errors"])
        self.assertEqual(result["verified_control_count_by_area"]["savar"], 1)
        self.assertEqual(result["verified_control_count_by_area"]["bhayli"], 1)

    def test_malformed_source_checksum_is_rejected(self) -> None:
        result = MODULE.validate_rows([point(source_sha256="not-a-sha256")])
        self.assertFalse(result["valid"])
        self.assertTrue(any("64-character hexadecimal" in e for e in result["errors"]))

    def test_empty_input_is_not_a_control_network(self) -> None:
        result = MODULE.validate_rows([])
        self.assertFalse(result["valid"])
        self.assertEqual(result["verified_control_count_by_area"], {})


if __name__ == "__main__":
    unittest.main()
