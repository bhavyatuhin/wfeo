from __future__ import annotations

import argparse
import csv
import json
import math
from datetime import date, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

AREAS = {"savar", "bhayli"}
TIMESTAMP_CONVENTIONS = {"interval_start", "interval_end", "observation_time", "receipt_time"}
QUANTITIES = {"interval_accumulation", "instantaneous_intensity", "cumulative_counter", "other"}
REQUIRED = (
    "study_area_id", "station_id", "official_station_name", "district",
    "latitude", "longitude", "timezone_iana", "timestamp_convention",
    "measurement_quantity", "measurement_units", "nominal_sampling_interval_minutes",
    "missing_value_semantics", "negative_value_semantics", "duplicate_timestamp_policy",
    "quality_flag_definition", "sensor_type", "manufacturer_model",
    "calibration_history_reference", "maintenance_history_reference",
    "operating_period_start", "operating_period_end", "station_relocation_history",
    "source_dataset_version", "source_url", "citation_terms", "verified_by",
    "verified_at", "metadata_evidence_reference",
)


def positive(
    value: str, field: str, errors: list[str], required: bool = True
) -> float | None:
    if not value.strip():
        if required:
            errors.append(f"{field} is required and must be positive")
        return None
    try:
        number = float(value)
    except ValueError:
        errors.append(f"{field} must be numeric")
        return None
    if not math.isfinite(number) or number <= 0:
        errors.append(f"{field} must be positive")
        return None
    return number


def validate_rows(rows: list[dict[str, str]]) -> dict[str, Any]:
    if not rows:
        return {
            "valid": False,
            "metadata_ready_station_count_by_area": {},
            "forcing_candidate_count": 0,
            "errors": [
                "input contains no station metadata rows; an empty template is not metadata"
            ],
            "records": [],
        }

    errors: list[str] = []
    seen: set[tuple[str, str]] = set()
    records: list[dict[str, Any]] = []
    ready = {"savar": 0, "bhayli": 0}

    for row_number, row in enumerate(rows, start=2):
        row_errors: list[str] = []
        missing = [field for field in REQUIRED if not row.get(field, "").strip()]
        if missing:
            row_errors.append(f"missing required fields: {', '.join(missing)}")

        area = row.get("study_area_id", "").strip().lower()
        station_id = row.get("station_id", "").strip()
        if area and area not in AREAS:
            row_errors.append("study_area_id must be savar or bhayli")
        if area and station_id:
            identity = (area, station_id)
            if identity in seen:
                row_errors.append("duplicate station_id within study_area_id")
            seen.add(identity)

        latitude = longitude = None
        try:
            latitude = float(row.get("latitude", ""))
            if not -90 <= latitude <= 90:
                raise ValueError
        except ValueError:
            row_errors.append("latitude must be numeric and between -90 and 90")
        try:
            longitude = float(row.get("longitude", ""))
            if not -180 <= longitude <= 180:
                raise ValueError
        except ValueError:
            row_errors.append("longitude must be numeric and between -180 and 180")

        timezone_name = row.get("timezone_iana", "").strip()
        if timezone_name:
            try:
                ZoneInfo(timezone_name)
            except (ZoneInfoNotFoundError, ValueError):
                row_errors.append("timezone_iana must be a valid IANA timezone")

        convention = row.get("timestamp_convention", "").strip()
        if convention and convention not in TIMESTAMP_CONVENTIONS:
            row_errors.append("timestamp_convention is not a supported explicit convention")

        quantity = row.get("measurement_quantity", "").strip()
        if quantity and quantity not in QUANTITIES:
            row_errors.append("measurement_quantity is not a supported quantity")
        if quantity == "other" and not row.get(
            "measurement_quantity_description", ""
        ).strip():
            row_errors.append(
                "measurement_quantity_description is required when quantity is other"
            )

        positive(
            row.get("nominal_sampling_interval_minutes", ""),
            "nominal_sampling_interval_minutes",
            row_errors,
        )
        accumulation = positive(
            row.get("accumulation_interval_minutes", ""),
            "accumulation_interval_minutes",
            row_errors,
            required=quantity == "interval_accumulation",
        )
        if quantity == "cumulative_counter" and not row.get(
            "counter_reset_policy", ""
        ).strip():
            row_errors.append("counter_reset_policy is required for cumulative_counter")

        source_url = row.get("source_url", "").strip()
        if source_url:
            parsed_url = urlparse(source_url)
            if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
                row_errors.append("source_url must be an absolute HTTP(S) URL")

        verified_at = row.get("verified_at", "").strip()
        if verified_at:
            try:
                parsed_time = datetime.fromisoformat(verified_at.replace("Z", "+00:00"))
                if parsed_time.tzinfo is None:
                    row_errors.append("verified_at must include a UTC offset")
            except ValueError:
                row_errors.append("verified_at must be ISO-8601 with a UTC offset")

        start_date = row.get("operating_period_start", "").strip()
        end_date = row.get("operating_period_end", "").strip()
        try:
            if start_date:
                date.fromisoformat(start_date)
        except ValueError:
            row_errors.append("operating_period_start must be an ISO date")
        try:
            if end_date:
                date.fromisoformat(end_date)
        except ValueError:
            row_errors.append("operating_period_end must be an ISO date")
        if start_date and end_date and end_date < start_date:
            row_errors.append("operating_period_end must not precede operating_period_start")

        if not row_errors and area in ready:
            ready[area] += 1

        records.append({
            "row_number": row_number,
            "study_area_id": area,
            "station_id": station_id,
            "metadata_status": (
                "metadata_ready_for_event_series_review"
                if not row_errors else "blocked_incomplete_or_invalid_metadata"
            ),
            "metadata_ready_for_event_series_review": not row_errors,
            "forcing_candidate": False,
            "latitude": latitude,
            "longitude": longitude,
            "timezone_iana": timezone_name or None,
            "timestamp_convention": convention or None,
            "measurement_quantity": quantity or None,
            "measurement_units": row.get("measurement_units", "").strip() or None,
            "nominal_sampling_interval_minutes": positive(
                row.get("nominal_sampling_interval_minutes", ""),
                "nominal_sampling_interval_minutes",
                [],
            ),
            "accumulation_interval_minutes": accumulation,
            "errors": row_errors,
        })
        errors.extend(f"row {row_number}: {message}" for message in row_errors)

    return {
        "valid": not errors,
        "metadata_ready_station_count_by_area": ready,
        "forcing_candidate_count": 0,
        "errors": errors,
        "records": records,
        "policy": (
            "Complete metadata permits event-series review only. It does not certify "
            "observations, event completeness, calibration, spatial representativeness "
            "or hydrologic forcing. No station is promoted to model forcing."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate provider-confirmed rainfall station metadata."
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
        "metadata_ready_station_count_by_area": result["metadata_ready_station_count_by_area"],
        "forcing_candidate_count": result["forcing_candidate_count"],
        "error_count": len(result["errors"]),
        "output": str(args.output),
    }, indent=2))
    if args.strict and not result["valid"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
