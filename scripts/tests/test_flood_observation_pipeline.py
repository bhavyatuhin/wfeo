from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "flood_observation_pipeline.py"
SPEC = importlib.util.spec_from_file_location("flood_observation_pipeline", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def row(index: int, *, split: str = "", event: str = "event-a", depth: float = 50,
        speed: float = 25, evidence: str = "field_observed", verified: str = "verified") -> dict[str, str]:
    return {
        "observation_id": f"obs-{index}", "event_id": event, "study_area_id": "savar",
        "road_segment_id": "way:123:edge:1", "osm_way_id": "123",
        "observed_at": "2026-10-06T10:30:00+06:00", "latitude": "23.85", "longitude": "90.26",
        "horizontal_accuracy_m": "3.5", "water_depth_mm": str(depth),
        "water_depth_min_mm": "", "water_depth_max_mm": "", "flow_velocity_m_s": "0.2",
        "flow_direction_deg": "90", "road_passability": "open_all", "vehicle_class": "car",
        "observed_speed_kmh": str(speed), "road_surface": "asphalt", "road_class": "primary",
        "measurement_method": "staff_gauge_from_dry_roadside", "depth_reference": "road_surface",
        "evidence_class": evidence, "verification_status": verified, "source_id": "field-log-1",
        "dataset_split": split,
    }


class ObservationValidationTests(unittest.TestCase):
    def test_accepts_timezone_aware_segment_observation(self) -> None:
        result = MODULE.validate_rows([row(1)])
        self.assertTrue(result["valid"], result["errors"])

    def test_rejects_timestamp_without_timezone(self) -> None:
        item = row(1)
        item["observed_at"] = "2026-10-06T10:30:00"
        result = MODULE.validate_rows([item])
        self.assertFalse(result["valid"])
        self.assertTrue(any("UTC offset" in error for error in result["errors"]))

    def test_rejects_invalid_depth_and_velocity(self) -> None:
        item = row(1)
        item["water_depth_mm"] = "-5"
        item["flow_velocity_m_s"] = "-0.2"
        result = MODULE.validate_rows([item])
        self.assertFalse(result["valid"])
        self.assertEqual(sum("cannot be negative" in error for error in result["errors"]), 2)

    def test_rejects_duplicate_ids(self) -> None:
        result = MODULE.validate_rows([row(1), row(1)])
        self.assertTrue(any("duplicate observation_id" in error for error in result["errors"]))


class CalibrationGateTests(unittest.TestCase):
    def test_refuses_small_or_non_independent_dataset(self) -> None:
        records = [row(i, split="train", event=f"event-{i % 3}") for i in range(12)]
        result = MODULE.calibrate(MODULE.validate_rows(records)["records"])
        self.assertFalse(result["eligible"])
        self.assertEqual(result["status"], "blocked_insufficient_evidence")

    def test_rejects_shared_events_between_train_and_holdout(self) -> None:
        records = []
        for i in range(30):
            records.append(row(i, split="train", event=f"train-{i % 3}", depth=20 + i * 5, speed=40 - i * 0.3))
        for i in range(10):
            records.append(row(100 + i, split="validation", event="train-0", depth=30 + i * 10, speed=35 - i * 0.2))
        result = MODULE.calibrate(MODULE.validate_rows(records)["records"])
        self.assertFalse(result["eligible"])
        self.assertTrue(any("disjoint" in blocker for blocker in result["blockers"]))

    def test_fits_only_after_independent_event_holdout_gate(self) -> None:
        records = []
        for i in range(36):
            depth = 10 + (i % 12) * 20
            speed = 60 - 55 * (depth / 1000)
            records.append(row(i, split="train", event=f"train-{i % 3}", depth=depth, speed=speed))
        for i in range(12):
            depth = 15 + (i % 10) * 22
            speed = 60 - 55 * (depth / 1000)
            records.append(row(100 + i, split="validation", event=f"holdout-{i % 2}", depth=depth, speed=speed))
        result = MODULE.calibrate(MODULE.validate_rows(records)["records"])
        self.assertTrue(result["eligible"], result)
        self.assertEqual(result["training"]["events"], 3)
        self.assertEqual(result["independent_validation"]["events"], 2)
        self.assertEqual(result["activation"], "manual_review_required_never_auto_activates")

    def test_does_not_pool_vehicle_classes(self) -> None:
        records = []
        for i in range(30):
            item = row(i, split="train", event=f"train-{i % 3}", depth=10 + i * 5,
                       speed=40 - i * 0.2)
            if i == 0:
                item["vehicle_class"] = "bus"
            records.append(item)
        for i in range(10):
            records.append(row(100 + i, split="validation", event=f"holdout-{i % 2}",
                               depth=20 + i * 10, speed=35 - i * 0.2))
        result = MODULE.calibrate(MODULE.validate_rows(records)["records"])
        self.assertFalse(result["eligible"])
        self.assertTrue(any("one vehicle class" in blocker for blocker in result["blockers"]))

    def test_media_reported_records_never_enter_calibration(self) -> None:
        records = []
        for i in range(40):
            records.append(row(i, split="train" if i < 30 else "validation",
                               event=f"event-{i % 4}", depth=10 + i * 5,
                               evidence="media_reported"))
        result = MODULE.calibrate(MODULE.validate_rows(records)["records"])
        self.assertFalse(result["eligible"])


if __name__ == "__main__":
    unittest.main()
