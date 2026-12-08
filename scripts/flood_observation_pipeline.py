#!/usr/bin/env python3
"""Validate timestamped road-flood observations and gate local depth-speed calibration.

This pipeline deliberately refuses to fit a model from incomplete, unverified, or
non-independent data. It never treats river stage, rainfall, or satellite pixels as
road-surface depth measurements.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

VALID_STUDIES = {"savar", "bhayli"}
VALID_EVIDENCE = {"field_observed", "agency_record", "satellite_classified", "media_reported", "osm_mapped", "model_derived"}
VALID_VERIFICATION = {"verified", "provisional", "unverified", "contradicted"}
VALID_SPLITS = {"train", "validation"}
VALID_PASSABILITY = {"open_all", "light_vehicles_only", "heavy_vehicles_only", "closed", "unknown"}
REQUIRED_COLUMNS = {
    "observation_id", "event_id", "study_area_id", "road_segment_id", "observed_at",
    "latitude", "longitude", "evidence_class", "verification_status", "source_id",
}
NUMERIC_FIELDS = (
    "latitude", "longitude", "horizontal_accuracy_m", "water_depth_mm",
    "water_depth_min_mm", "water_depth_max_mm", "flow_velocity_m_s",
    "flow_direction_deg", "observed_speed_kmh",
)


def _number(value: str, field: str, row_number: int, errors: list[str]) -> float | None:
    if value is None or value.strip() == "":
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        errors.append(f"row {row_number}: {field} must be numeric")
        return None
    if not math.isfinite(result):
        errors.append(f"row {row_number}: {field} must be finite")
        return None
    return result


def validate_rows(rows: list[dict[str, str]]) -> dict[str, Any]:
    errors: list[str] = []
    seen_ids: set[str] = set()
    normalized: list[dict[str, Any]] = []

    for index, raw in enumerate(rows, start=2):
        row = {key: (value or "").strip() for key, value in raw.items()}
        for field in REQUIRED_COLUMNS:
            if not row.get(field):
                errors.append(f"row {index}: missing required field {field}")

        observation_id = row.get("observation_id", "")
        if observation_id:
            if observation_id in seen_ids:
                errors.append(f"row {index}: duplicate observation_id {observation_id}")
            seen_ids.add(observation_id)

        if row.get("study_area_id") and row["study_area_id"] not in VALID_STUDIES:
            errors.append(f"row {index}: study_area_id must be one of {sorted(VALID_STUDIES)}")
        if row.get("evidence_class") and row["evidence_class"] not in VALID_EVIDENCE:
            errors.append(f"row {index}: invalid evidence_class")
        if row.get("verification_status") and row["verification_status"] not in VALID_VERIFICATION:
            errors.append(f"row {index}: invalid verification_status")
        if row.get("dataset_split") and row["dataset_split"] not in VALID_SPLITS:
            errors.append(f"row {index}: dataset_split must be train, validation, or blank")
        if row.get("road_passability") and row["road_passability"] not in VALID_PASSABILITY:
            errors.append(f"row {index}: invalid road_passability")

        if row.get("observed_at"):
            try:
                timestamp = datetime.fromisoformat(row["observed_at"].replace("Z", "+00:00"))
                if timestamp.tzinfo is None or timestamp.utcoffset() is None:
                    errors.append(f"row {index}: observed_at must include a UTC offset or Z")
            except ValueError:
                errors.append(f"row {index}: observed_at must be ISO-8601")
        else:
            timestamp = None

        values = {field: _number(row.get(field, ""), field, index, errors) for field in NUMERIC_FIELDS}
        lat, lon = values["latitude"], values["longitude"]
        if lat is not None and not -90 <= lat <= 90:
            errors.append(f"row {index}: latitude outside [-90, 90]")
        if lon is not None and not -180 <= lon <= 180:
            errors.append(f"row {index}: longitude outside [-180, 180]")
        for field in ("horizontal_accuracy_m", "water_depth_mm", "water_depth_min_mm",
                      "water_depth_max_mm", "flow_velocity_m_s", "observed_speed_kmh"):
            value = values[field]
            if value is not None and value < 0:
                errors.append(f"row {index}: {field} cannot be negative")
        direction = values["flow_direction_deg"]
        if direction is not None and not 0 <= direction < 360:
            errors.append(f"row {index}: flow_direction_deg must be in [0, 360)")
        low, high = values["water_depth_min_mm"], values["water_depth_max_mm"]
        if low is not None and high is not None and low > high:
            errors.append(f"row {index}: water_depth_min_mm exceeds water_depth_max_mm")
        depth = values["water_depth_mm"]
        if depth is not None and low is not None and high is not None and not low <= depth <= high:
            errors.append(f"row {index}: water_depth_mm outside its reported min/max range")

        if not any(values[field] is not None for field in (
            "water_depth_mm", "flow_velocity_m_s", "observed_speed_kmh"
        )) and row.get("road_passability", "") in ("", "unknown"):
            errors.append(f"row {index}: record needs a depth, velocity, speed, or known passability observation")

        normalized.append({
            **row,
            **values,
            "_timestamp": timestamp,
        })

    return {
        "valid": not errors,
        "row_count": len(rows),
        "errors": errors,
        "records": normalized,
    }


def _solve_3x3(matrix: list[list[float]], vector: list[float]) -> list[float]:
    augmented = [matrix[i][:] + [vector[i]] for i in range(3)]
    for col in range(3):
        pivot = max(range(col, 3), key=lambda row: abs(augmented[row][col]))
        if abs(augmented[pivot][col]) < 1e-12:
            raise ValueError("depth observations do not span enough distinct values to fit a quadratic")
        augmented[col], augmented[pivot] = augmented[pivot], augmented[col]
        scale = augmented[col][col]
        augmented[col] = [value / scale for value in augmented[col]]
        for row in range(3):
            if row == col:
                continue
            factor = augmented[row][col]
            augmented[row] = [
                augmented[row][j] - factor * augmented[col][j] for j in range(4)
            ]
    return [augmented[i][3] for i in range(3)]


def _fit_quadratic(records: list[dict[str, Any]]) -> tuple[float, float, float]:
    # Fit speed_kmh = a * depth_m^2 + b * depth_m + c.
    matrix = [[0.0] * 3 for _ in range(3)]
    vector = [0.0] * 3
    for record in records:
        x = float(record["water_depth_mm"]) / 1000.0
        y = float(record["observed_speed_kmh"])
        features = [x * x, x, 1.0]
        for i in range(3):
            vector[i] += features[i] * y
            for j in range(3):
                matrix[i][j] += features[i] * features[j]
    a, b, c = _solve_3x3(matrix, vector)
    return a, b, c


def _metrics(records: list[dict[str, Any]], coefficients: tuple[float, float, float]) -> dict[str, float]:
    a, b, c = coefficients
    errors = []
    observed = []
    for record in records:
        depth_m = float(record["water_depth_mm"]) / 1000.0
        prediction = a * depth_m**2 + b * depth_m + c
        errors.append(prediction - float(record["observed_speed_kmh"]))
        observed.append(float(record["observed_speed_kmh"]))
    mae = sum(abs(error) for error in errors) / len(errors)
    rmse = math.sqrt(sum(error * error for error in errors) / len(errors))
    mean = sum(observed) / len(observed)
    total = sum((value - mean) ** 2 for value in observed)
    r_squared = 1.0 - sum(error * error for error in errors) / total if total > 0 else 0.0
    return {"mae_kmh": mae, "rmse_kmh": rmse, "r_squared": r_squared}


def calibrate(records: list[dict[str, Any]], *, min_train: int = 30, min_validation: int = 10) -> dict[str, Any]:
    eligible = [
        row for row in records
        if row.get("evidence_class") in {"field_observed", "agency_record"}
        and row.get("verification_status") == "verified"
        and row.get("source_id")
        and row.get("measurement_method")
        and row.get("dataset_split") in VALID_SPLITS
        and row.get("water_depth_mm") is not None
        and row.get("observed_speed_kmh") is not None
        and row.get("vehicle_class")
        and row.get("event_id")
        and row.get("road_segment_id")
    ]
    train = [row for row in eligible if row["dataset_split"] == "train"]
    validation = [row for row in eligible if row["dataset_split"] == "validation"]
    train_events = {row["event_id"] for row in train}
    validation_events = {row["event_id"] for row in validation}
    study_areas = {row["study_area_id"] for row in eligible}
    vehicle_classes = {row["vehicle_class"] for row in eligible}
    blockers = []
    if len(study_areas) > 1:
        blockers.append("calibrate one study area at a time; do not pool Savar and Bhayli")
    if len(vehicle_classes) > 1:
        blockers.append("calibrate one vehicle class at a time; do not pool vehicle response curves")
    if len(train) < min_train:
        blockers.append(f"need at least {min_train} verified training pairs; found {len(train)}")
    if len(validation) < min_validation:
        blockers.append(f"need at least {min_validation} verified holdout pairs; found {len(validation)}")
    if len(train_events) < 3:
        blockers.append(f"need at least 3 training events; found {len(train_events)}")
    if not validation_events:
        blockers.append("need at least 1 independent validation event")
    if train_events & validation_events:
        blockers.append("training and validation events must be disjoint")
    if len({round(float(row["water_depth_mm"]), 1) for row in train}) < 3:
        blockers.append("training observations must span at least 3 distinct depth values")
    if blockers:
        return {"eligible": False, "status": "blocked_insufficient_evidence", "blockers": blockers,
                "eligible_pair_count": len(eligible), "training_pair_count": len(train),
                "validation_pair_count": len(validation)}

    try:
        coefficients = _fit_quadratic(train)
    except ValueError as exc:
        return {"eligible": False, "status": "blocked_insufficient_evidence", "blockers": [str(exc)]}

    # Reject a curve that predicts increasing speed anywhere in the measured training domain.
    depths = [float(row["water_depth_mm"]) / 1000.0 for row in train]
    a, b, c = coefficients
    derivatives = [2 * a * depth + b for depth in (min(depths), max(depths))]
    if max(derivatives) > 1e-6:
        return {"eligible": False, "status": "blocked_nonphysical_curve",
                "blockers": ["fitted curve increases speed over part of the observed training depth range"],
                "coefficients": {"a_per_m2": a, "b_per_m": b, "c_kmh": c}}

    validation_metrics = _metrics(validation, coefficients)
    baseline_coefficients = (0.0009 * 1_000_000, -0.5529 * 1000, 86.9448)
    baseline_metrics = _metrics(validation, baseline_coefficients)
    return {
        "eligible": True,
        "status": "validated_candidate" if validation_metrics["rmse_kmh"] < baseline_metrics["rmse_kmh"] else "not_better_than_literature_baseline",
        "coefficients": {"a_per_m2": a, "b_per_m": b, "c_kmh": c},
        "training": {"pairs": len(train), "events": len(train_events)},
        "independent_validation": {"pairs": len(validation), "events": len(validation_events), **validation_metrics},
        "literature_baseline_validation": baseline_metrics,
        "improvement_over_baseline_rmse_kmh": baseline_metrics["rmse_kmh"] - validation_metrics["rmse_kmh"],
        "activation": "manual_review_required_never_auto_activates",
        "flow_velocity_model": "not_fitted_separately",
    }


def run_pipeline(input_path: Path, output_path: Path | None = None, *, attempt_calibration: bool = False) -> dict[str, Any]:
    with input_path.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
        if missing:
            report = {"valid": False, "row_count": 0, "errors": [f"missing CSV columns: {sorted(missing)}"]}
        else:
            validation = validate_rows(list(reader))
            report = {key: value for key, value in validation.items() if key != "records"}
            report["evidence_class_counts"] = dict(Counter(row.get("evidence_class", "") for row in validation["records"]))
            report["velocity_observation_count"] = sum(row.get("flow_velocity_m_s") is not None for row in validation["records"])
            report["calibration"] = (
                calibrate(validation["records"]) if attempt_calibration and validation["valid"]
                else {"status": "not_attempted"}
            )
    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Observation CSV")
    parser.add_argument("--output", type=Path, help="Optional JSON audit report")
    parser.add_argument("--calibrate", action="store_true", help="Attempt calibration only if the evidence gate passes")
    args = parser.parse_args()
    report = run_pipeline(args.input, args.output, attempt_calibration=args.calibrate)
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0 if report["valid"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
