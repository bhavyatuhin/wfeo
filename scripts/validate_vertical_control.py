from __future__ import annotations

import argparse
import csv
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

AREAS = {"savar", "bhayli"}
POINT_TYPES = {
    "official_benchmark", "project_benchmark", "temporary_benchmark", "check_point"
}
CONTROL_STATUSES = {"verified", "provisional", "unverified", "rejected"}
VERIFIABLE_EVIDENCE = {"official_gis", "as_built_document", "field_surveyed"}
REQUIRED = (
    "control_point_id", "study_area_id", "point_type", "longitude", "latitude",
    "source_crs", "elevation_m", "vertical_datum", "benchmark_authority",
    "benchmark_identifier", "survey_method", "horizontal_accuracy_m",
    "vertical_accuracy_m", "survey_equipment", "equipment_calibration_reference",
    "survey_operator", "observed_at_utc", "source_evidence_class", "control_status",
)


def finite_number(
    row: dict[str, str], field: str, errors: list[str], positive: bool = False
) -> float | None:
    value = row.get(field, "").strip()
    if not value:
        errors.append(f"{field} is required")
        return None
    try:
        number = float(value)
    except ValueError:
        errors.append(f"{field} must be numeric")
        return None
    if not math.isfinite(number):
        errors.append(f"{field} must be finite")
        return None
    if positive and number <= 0:
        errors.append(f"{field} must be positive")
        return None
    return number


def utc_timestamp(value: str, field: str, errors: list[str]) -> None:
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


def validate_rows(rows: list[dict[str, str]]) -> dict[str, Any]:
    if not rows:
        return {
            "valid": False,
            "verified_control_count_by_area": {},
            "errors": ["input contains no control-point records"],
            "records": [],
            "datum_transforms_performed": 0,
        }

    errors: list[str] = []
    seen: set[tuple[str, str]] = set()
    records: list[dict[str, Any]] = []
    verified = {"savar": 0, "bhayli": 0}

    for row_number, row in enumerate(rows, start=2):
        row_errors: list[str] = []
        missing = [field for field in REQUIRED if not row.get(field, "").strip()]
        if missing:
            row_errors.append(f"missing required fields: {', '.join(missing)}")

        area = row.get("study_area_id", "").strip().lower()
        point_id = row.get("control_point_id", "").strip()
        if area not in AREAS:
            row_errors.append("study_area_id must be savar or bhayli")
        if area and point_id:
            identity = (area, point_id)
            if identity in seen:
                row_errors.append("duplicate control_point_id within study_area_id")
            seen.add(identity)

        point_type = row.get("point_type", "").strip()
        if point_type and point_type not in POINT_TYPES:
            row_errors.append("point_type is not a supported control-point type")

        longitude = finite_number(row, "longitude", row_errors)
        latitude = finite_number(row, "latitude", row_errors)
        elevation = finite_number(row, "elevation_m", row_errors)
        horizontal_accuracy = finite_number(
            row, "horizontal_accuracy_m", row_errors, positive=True
        )
        vertical_accuracy = finite_number(
            row, "vertical_accuracy_m", row_errors, positive=True
        )
        if longitude is not None and not -180 <= longitude <= 180:
            row_errors.append("longitude must be between -180 and 180")
        if latitude is not None and not -90 <= latitude <= 90:
            row_errors.append("latitude must be between -90 and 90")

        utc_timestamp(row.get("observed_at_utc", ""), "observed_at_utc", row_errors)
        if row.get("reviewed_at_utc", "").strip():
            utc_timestamp(row["reviewed_at_utc"], "reviewed_at_utc", row_errors)

        evidence_class = row.get("source_evidence_class", "").strip()
        if evidence_class and evidence_class not in VERIFIABLE_EVIDENCE:
            row_errors.append(
                "source_evidence_class must be official_gis, as_built_document, or field_surveyed"
            )

        status = row.get("control_status", "").strip()
        if status and status not in CONTROL_STATUSES:
            row_errors.append("control_status is not a supported status")
        source_url = row.get("source_url", "").strip()
        source_document = row.get("source_document", "").strip()
        if source_url:
            parsed = urlparse(source_url)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                row_errors.append("source_url must be an absolute HTTP(S) URL")
        if not source_url and not source_document:
            row_errors.append("source_url or source_document is required")

        digest = row.get("source_sha256", "").strip()
        if digest and not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
            row_errors.append("source_sha256 must be a 64-character hexadecimal digest")

        if status == "verified":
            for field in ("reviewed_by", "reviewed_at_utc", "source_sha256"):
                if not row.get(field, "").strip():
                    row_errors.append(f"{field} is required for verified control")
            if evidence_class not in VERIFIABLE_EVIDENCE:
                row_errors.append("verified control requires authoritative/survey evidence")

        if not row_errors and status == "verified" and area in verified:
            verified[area] += 1

        records.append({
            "row_number": row_number,
            "control_point_id": point_id,
            "study_area_id": area,
            "control_status": status or None,
            "verified_control": status == "verified" and not row_errors,
            "longitude": longitude,
            "latitude": latitude,
            "elevation_m": elevation,
            "vertical_datum": row.get("vertical_datum", "").strip() or None,
            "horizontal_accuracy_m": horizontal_accuracy,
            "vertical_accuracy_m": vertical_accuracy,
            "errors": row_errors,
        })
        errors.extend(f"row {row_number}: {message}" for message in row_errors)

    return {
        "valid": not errors,
        "verified_control_count_by_area": verified,
        "errors": errors,
        "records": records,
        "datum_transforms_performed": 0,
        "policy": (
            "This validator checks provenance and metadata only. It does not transform "
            "vertical datums, certify survey accuracy, or approve engineering design. "
            "Savar and Bhayli control networks remain separate."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate vertical control point metadata and evidence."
    )
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    with args.input.open(newline="", encoding="utf-8-sig") as source:
        rows = list(csv.DictReader(source))
    result = validate_rows(rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({
        "valid": result["valid"],
        "verified_control_count_by_area": result["verified_control_count_by_area"],
        "error_count": len(result["errors"]),
        "datum_transforms_performed": result["datum_transforms_performed"],
        "output": str(args.output),
    }, indent=2))
    if args.strict and not result["valid"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
