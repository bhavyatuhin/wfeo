from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

CONTROL_SCRIPT = Path(__file__).resolve().with_name("validate_vertical_control.py")
SPEC = importlib.util.spec_from_file_location("validate_vertical_control", CONTROL_SCRIPT)
CONTROL_MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(CONTROL_MODULE)
validate_control_rows = CONTROL_MODULE.validate_rows

AREAS = {"savar", "bhayli"}
LEVEL_FIELDS = (
    "invert_upstream_m", "invert_downstream_m", "cover_or_road_level_m",
    "road_centre_level_m", "road_edge_level_m", "adjacent_low_point_level_m",
    "deck_level_m", "water_mark_level_m", "water_surface_elevation_m",
    "road_reference_elevation_m",
)
SURVEY_REQUIRED = (
    "vertical_control_point_id", "vertical_datum", "vertical_control_method",
    "horizontal_accuracy_m", "vertical_accuracy_m", "survey_equipment",
    "equipment_calibration_reference",
    "survey_operator", "reviewed_by", "reviewed_at_utc",
)


def _utc(value: str, field: str, errors: list[str]) -> None:
    if not value.strip():
        errors.append(f"{field} is required")
        return
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        errors.append(f"{field} must be ISO-8601 with a UTC offset")
        return
    if parsed.tzinfo is None or parsed.utcoffset() != timezone.utc.utcoffset(parsed):
        errors.append(f"{field} must be expressed in UTC")


def _positive(value: str, field: str, errors: list[str]) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        errors.append(f"{field} must be numeric")
        return None
    if not math.isfinite(number) or number <= 0:
        errors.append(f"{field} must be finite and positive")
        return None
    return number


def validate_survey_rows(
    survey_rows: list[dict[str, str]],
    control_rows: list[dict[str, str]],
) -> dict[str, Any]:
    control_audit = validate_control_rows(control_rows)
    verified_controls: dict[tuple[str, str], str] = {}
    if control_audit["valid"]:
        for record in control_audit["records"]:
            if record["verified_control"]:
                verified_controls[
                    (record["study_area_id"], record["control_point_id"])
                ] = record["vertical_datum"]

    if not survey_rows:
        return {
            "valid": False,
            "linked_survey_count_by_area": {},
            "verified_control_registry_valid": control_audit["valid"],
            "errors": ["input contains no survey records"],
            "records": [],
            "datum_transforms_performed": 0,
        }

    errors: list[str] = []
    linked = {"savar": 0, "bhayli": 0}
    records: list[dict[str, Any]] = []

    for row_number, row in enumerate(survey_rows, start=2):
        row_errors: list[str] = []
        area = row.get("study_id", row.get("study_area_id", "")).strip().lower()
        if area not in AREAS:
            row_errors.append("study_id must be savar or bhayli")

        measured_levels = [
            field for field in LEVEL_FIELDS if row.get(field, "").strip()
        ]
        control_id = row.get("vertical_control_point_id", "").strip()
        datum = row.get("vertical_datum", "").strip()

        for field in measured_levels:
            try:
                value = float(row[field])
                if not math.isfinite(value):
                    raise ValueError
            except ValueError:
                row_errors.append(f"{field} must be a finite numeric elevation")

        if measured_levels:
            missing = [
                field for field in SURVEY_REQUIRED
                if not row.get(field, "").strip()
            ]
            if missing:
                row_errors.append(
                    f"measured elevations require: {', '.join(missing)}"
                )
            if row.get("horizontal_accuracy_m", "").strip():
                _positive(row["horizontal_accuracy_m"], "horizontal_accuracy_m", row_errors)
            if row.get("vertical_accuracy_m", "").strip():
                _positive(row["vertical_accuracy_m"], "vertical_accuracy_m", row_errors)
            time_field = (
                "survey_date_utc" if row.get("survey_date_utc", "").strip()
                else "observed_at" if row.get("observed_at", "").strip()
                else ""
            )
            if not time_field:
                row_errors.append("survey_date_utc or observed_at is required")
            else:
                _utc(row[time_field], time_field, row_errors)
            method = row.get("survey_method", "").strip() or row.get(
                "measurement_method", ""
            ).strip()
            if not method:
                row_errors.append("survey_method or measurement_method is required")
            if row.get("reviewed_at_utc", "").strip():
                _utc(row["reviewed_at_utc"], "reviewed_at_utc", row_errors)

        if control_id:
            identity = (area, control_id)
            if identity not in verified_controls:
                row_errors.append(
                    "vertical_control_point_id does not reference a verified control "
                    "point in the same study area"
                )
            elif datum and verified_controls[identity] != datum:
                row_errors.append(
                    "survey vertical_datum does not match the referenced control point"
                )
        elif measured_levels:
            row_errors.append(
                "vertical_control_point_id is required for any absolute elevation"
            )

        if not row_errors and measured_levels and area in linked:
            linked[area] += 1

        records.append({
            "row_number": row_number,
            "study_area_id": area,
            "vertical_control_point_id": control_id or None,
            "vertical_datum": datum or None,
            "measured_level_fields": measured_levels,
            "survey_status": (
                "vertical_control_link_verified"
                if measured_levels and not row_errors
                else "no_absolute_levels_recorded"
                if not measured_levels and not row_errors
                else "blocked_vertical_control_or_survey_metadata"
            ),
            "errors": row_errors,
        })
        errors.extend(f"row {row_number}: {message}" for message in row_errors)

    if not control_audit["valid"]:
        errors.append("control-point registry contains invalid records; no links accepted")

    return {
        "valid": not errors,
        "linked_survey_count_by_area": linked,
        "verified_control_registry_valid": control_audit["valid"],
        "verified_control_count_by_area": control_audit.get(
            "verified_control_count_by_area", {}
        ),
        "errors": errors,
        "records": records,
        "datum_transforms_performed": 0,
        "policy": (
            "Absolute survey elevations require a verified control point in the same "
            "study area and an exact vertical-datum match. No datum conversion is "
            "attempted. Relative water depth may be recorded separately with its "
            "measurement method and reference surface."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Check drainage/road survey elevations against verified control points."
    )
    parser.add_argument("--survey-input", type=Path, required=True)
    parser.add_argument("--control-input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()

    with args.survey_input.open(newline="", encoding="utf-8-sig") as source:
        survey_rows = list(csv.DictReader(source))
    with args.control_input.open(newline="", encoding="utf-8-sig") as source:
        control_rows = list(csv.DictReader(source))
    result = validate_survey_rows(survey_rows, control_rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({
        "valid": result["valid"],
        "linked_survey_count_by_area": result["linked_survey_count_by_area"],
        "verified_control_registry_valid": result["verified_control_registry_valid"],
        "error_count": len(result["errors"]),
        "output": str(args.output),
    }, indent=2))
    if args.strict and not result["valid"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
