from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "validate_survey_control_links.py"
SPEC = importlib.util.spec_from_file_location("validate_survey_control_links", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def control(**overrides: str) -> dict[str, str]:
    row = {
        "control_point_id": "SAVAR-BM-001",
        "study_area_id": "savar",
        "point_type": "official_benchmark",
        "longitude": "90.25718",
        "latitude": "23.84713",
        "source_crs": "EPSG:4326",
        "elevation_m": "8.25",
        "vertical_datum": "PWD",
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
        "source_sha256": "b" * 64,
        "reviewed_by": "Independent reviewer",
        "reviewed_at_utc": "2026-12-09T05:00:00Z",
        "control_status": "verified",
    }
    row.update(overrides)
    return row


def survey(**overrides: str) -> dict[str, str]:
    row = {
        "study_id": "savar",
        "vertical_control_point_id": "SAVAR-BM-001",
        "vertical_datum": "PWD",
        "vertical_control_method": "Differential levelling from official BM",
        "horizontal_accuracy_m": "0.02",
        "vertical_accuracy_m": "0.005",
        "survey_date_utc": "2026-12-09T06:00:00Z",
        "survey_method": "Differential levelling",
        "survey_equipment": "Digital level",
        "equipment_calibration_reference": "Calibration certificate CAL-001",
        "survey_operator": "Qualified survey team",
        "reviewed_by": "Independent reviewer",
        "reviewed_at_utc": "2026-12-09T07:00:00Z",
        "invert_upstream_m": "6.42",
    }
    row.update(overrides)
    return row


class SurveyControlLinkTests(unittest.TestCase):
    def test_matching_verified_control_and_datum_pass(self) -> None:
        result = MODULE.validate_survey_rows([survey()], [control()])
        self.assertTrue(result["valid"], result["errors"])
        self.assertEqual(result["linked_survey_count_by_area"]["savar"], 1)
        self.assertEqual(result["datum_transforms_performed"], 0)

    def test_mismatched_vertical_datum_is_rejected(self) -> None:
        result = MODULE.validate_survey_rows(
            [survey(vertical_datum="MSL")], [control()]
        )
        self.assertFalse(result["valid"])
        self.assertTrue(any("does not match" in e for e in result["errors"]))

    def test_unverified_control_cannot_support_elevation(self) -> None:
        result = MODULE.validate_survey_rows(
            [survey()], [control(control_status="provisional")]
        )
        self.assertFalse(result["valid"])
        self.assertTrue(any("does not reference a verified control" in e
                            for e in result["errors"]))

    def test_missing_control_link_blocks_absolute_elevation(self) -> None:
        result = MODULE.validate_survey_rows(
            [survey(vertical_control_point_id="")], [control()]
        )
        self.assertFalse(result["valid"])
        self.assertTrue(any("is required for any absolute elevation" in e
                            for e in result["errors"]))

    def test_control_from_other_study_area_is_not_reused(self) -> None:
        result = MODULE.validate_survey_rows(
            [survey(study_id="bhayli")], [control()]
        )
        self.assertFalse(result["valid"])
        self.assertTrue(any("same study area" in e for e in result["errors"]))

    def test_bad_accuracy_is_rejected(self) -> None:
        result = MODULE.validate_survey_rows(
            [survey(vertical_accuracy_m="nan")], [control()]
        )
        self.assertFalse(result["valid"])
        self.assertTrue(any("finite and positive" in e for e in result["errors"]))

    def test_road_flood_observation_absolute_levels_use_observed_at_and_measurement_method(self) -> None:
        row = survey(
            study_id="savar",
            invert_upstream_m="",
            water_surface_elevation_m="8.6",
            road_reference_elevation_m="8.2",
            survey_date_utc="",
            survey_method="",
            observed_at="2026-12-09T08:00:00Z",
            measurement_method="Staff gauge and surveyed road reference",
        )
        result = MODULE.validate_survey_rows([row], [control()])
        self.assertTrue(result["valid"], result["errors"])
        self.assertEqual(result["linked_survey_count_by_area"]["savar"], 1)

    def test_relative_only_record_does_not_claim_vertical_control(self) -> None:
        row = survey(
            invert_upstream_m="",
            vertical_control_point_id="",
            vertical_datum="",
            vertical_control_method="",
            horizontal_accuracy_m="",
            vertical_accuracy_m="",
            survey_date_utc="",
            survey_method="",
            survey_equipment="",
            equipment_calibration_reference="",
            survey_operator="",
            reviewed_by="",
            reviewed_at_utc="",
        )
        result = MODULE.validate_survey_rows([row], [control()])
        self.assertTrue(result["valid"], result["errors"])
        self.assertEqual(result["records"][0]["survey_status"], "no_absolute_levels_recorded")


if __name__ == "__main__":
    unittest.main()
