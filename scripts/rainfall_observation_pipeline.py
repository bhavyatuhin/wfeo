#!/usr/bin/env python3
"""Validate timestamped rainfall observations without inventing spatial detail.

Rainfall is stored as an accumulation (mm) over an explicit interval. This
module does not interpolate rainfall or convert rainfall into runoff, depth,
or road passability. Gauge, radar, satellite, reanalysis and media evidence
remain separate.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REQUIRED_FIELDS = (
    "rainfall_observation_id", "event_id", "study_area_id",
    "station_or_cell_id", "observed_at", "period_start", "period_end",
    "latitude", "longitude", "rainfall_mm", "measurement_type",
    "spatial_support_type", "source_product", "source_version",
    "evidence_class", "quality_status", "source_id", "source_url",
)
EVIDENCE_TYPES = {
    "field_gauge_observed": "point_gauge",
    "agency_gauge_record": "point_gauge",
    "radar_estimate": "radar_pixel",
    "satellite_estimate": "satellite_grid_cell",
    "reanalysis_estimate": "reanalysis_grid_cell",
    "media_reported": "media_report",
}
SPATIAL_SUPPORT = {
    "point_gauge": "station_point",
    "radar_pixel": "grid_cell",
    "satellite_grid_cell": "grid_cell",
    "reanalysis_grid_cell": "grid_cell",
    "media_report": "regional_report",
}
QUALITY = {"good", "suspect", "unverified", "missing"}
STUDY_AREAS = {"savar", "bhayli"}


def _number(value: Any, field: str, row_number: int, errors: list[str],
            *, required: bool = True, minimum: float | None = None,
            maximum: float | None = None) -> float | None:
    if value is None or str(value).strip() == "":
        if required:
            errors.append(f"row {row_number}: {field} is required")
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        errors.append(f"row {row_number}: {field} must be numeric")
        return None
    if not math.isfinite(result):
        errors.append(f"row {row_number}: {field} must be finite")
        return None
    if minimum is not None and result < minimum:
        errors.append(f"row {row_number}: {field} must be >= {minimum}")
    if maximum is not None and result > maximum:
        errors.append(f"row {row_number}: {field} must be <= {maximum}")
    return result


def _timestamp(value: Any, field: str, row_number: int,
               errors: list[str]) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except (TypeError, ValueError):
        errors.append(f"row {row_number}: {field} must be ISO-8601")
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        errors.append(f"row {row_number}: {field} must include a UTC offset")
        return None
    return parsed


def validate_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    errors: list[str] = []
    if not rows:
        errors.append("input contains no observation rows; an empty template is not a dataset")
    warnings: list[str] = []
    seen: set[str] = set()
    valid_records: list[dict[str, Any]] = []
    evidence_counts: Counter[str] = Counter()
    gauge_station_ids: set[tuple[str, str]] = set()

    for index, raw in enumerate(rows, start=2):
        row = {str(k): ("" if v is None else str(v).strip())
               for k, v in raw.items()}
        row_errors_before = len(errors)
        for field in REQUIRED_FIELDS:
            if field == "rainfall_mm" and row.get("quality_status") == "missing":
                continue
            if not row.get(field):
                errors.append(f"row {index}: {field} is required")

        observation_id = row.get("rainfall_observation_id", "")
        if observation_id:
            if observation_id in seen:
                errors.append(f"row {index}: duplicate rainfall_observation_id {observation_id}")
            seen.add(observation_id)

        area = row.get("study_area_id", "").lower()
        if area and area not in STUDY_AREAS:
            errors.append(f"row {index}: study_area_id must be savar or bhayli")

        evidence = row.get("evidence_class", "")
        measurement = row.get("measurement_type", "")
        support = row.get("spatial_support_type", "")
        if evidence and evidence not in EVIDENCE_TYPES:
            errors.append(f"row {index}: unsupported evidence_class {evidence}")
        if measurement and measurement not in SPATIAL_SUPPORT:
            errors.append(f"row {index}: unsupported measurement_type {measurement}")
        if evidence in EVIDENCE_TYPES and measurement and EVIDENCE_TYPES[evidence] != measurement:
            errors.append(f"row {index}: evidence_class and measurement_type are incompatible")
        if measurement in SPATIAL_SUPPORT and support and SPATIAL_SUPPORT[measurement] != support:
            errors.append(f"row {index}: measurement_type and spatial_support_type are incompatible")

        quality = row.get("quality_status", "")
        if quality and quality not in QUALITY:
            errors.append(f"row {index}: quality_status must be one of {sorted(QUALITY)}")

        observed_at = _timestamp(row.get("observed_at"), "observed_at", index, errors)
        period_start = _timestamp(row.get("period_start"), "period_start", index, errors)
        period_end = _timestamp(row.get("period_end"), "period_end", index, errors)
        if period_start and period_end and period_end <= period_start:
            errors.append(f"row {index}: period_end must be later than period_start")
        if observed_at and period_start and period_end and not period_start <= observed_at <= period_end:
            errors.append(f"row {index}: observed_at must fall within the accumulation interval")

        lat = _number(row.get("latitude"), "latitude", index, errors, minimum=-90, maximum=90)
        lon = _number(row.get("longitude"), "longitude", index, errors, minimum=-180, maximum=180)
        rainfall = _number(row.get("rainfall_mm"), "rainfall_mm", index, errors,
                           required=quality != "missing", minimum=0)
        if quality == "missing" and row.get("rainfall_mm", ""):
            errors.append(f"row {index}: missing quality_status requires blank rainfall_mm")
        resolution = _number(row.get("spatial_resolution_km"), "spatial_resolution_km",
                             index, errors, required=False, minimum=0)
        if measurement == "point_gauge" and resolution not in (None, 0):
            errors.append(f"row {index}: point_gauge spatial_resolution_km must be blank or 0")
        if measurement in {"satellite_grid_cell", "reanalysis_grid_cell", "radar_pixel"} and (
            resolution is None or resolution <= 0
        ):
            errors.append(f"row {index}: gridded rainfall requires positive spatial_resolution_km")

        if len(errors) == row_errors_before:
            record = dict(row)
            record["latitude"] = lat
            record["longitude"] = lon
            record["rainfall_mm"] = rainfall
            record["spatial_resolution_km"] = resolution
            record["period_duration_hours"] = round(
                (period_end - period_start).total_seconds() / 3600, 6
            )
            record["timestamps_utc"] = {
                "observed_at": observed_at.astimezone(UTC).isoformat(),
                "period_start": period_start.astimezone(UTC).isoformat(),
                "period_end": period_end.astimezone(UTC).isoformat(),
            }
            valid_records.append(record)
            evidence_counts[evidence] += 1
            if evidence in {"field_gauge_observed", "agency_gauge_record"} and quality == "good":
                gauge_station_ids.add((area, row["station_or_cell_id"]))

    if any(row.get("evidence_class") == "media_reported" for row in rows):
        warnings.append("Media-reported rainfall is contextual evidence, not a gauge observation.")
    if any(row.get("measurement_type") in {"satellite_grid_cell", "reanalysis_grid_cell", "radar_pixel"}
           for row in rows):
        warnings.append("Gridded products retain their native pixel support; do not treat them as point gauges.")
    if any(row.get("evidence_class") == "agency_gauge_record" for row in rows):
        warnings.append("Agency records require original station metadata, quality flags and usage permission.")
    warnings.append("This audit does not interpolate rainfall or infer runoff, inundation depth or road passability.")

    return {
        "valid": not errors,
        "row_count": len(rows),
        "valid_row_count": len(valid_records),
        "invalid_row_count": len(rows) - len(valid_records),
        "errors": errors,
        "warnings": warnings,
        "evidence_class_counts": dict(evidence_counts),
        "verified_gauge_station_count_by_area": {
            area: len({station for study, station in gauge_station_ids if study == area})
            for area in sorted(STUDY_AREAS)
        },
        "records": valid_records,
    }



def build_event_series(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Build source-separated event rainfall intervals without filling temporal gaps.

    Only quality-accepted point-gauge records can be marked as rainfall forcing.
    Gridded products and media reports are retained as context series. Overlapping
    intervals block forcing eligibility; missing/suspect readings are never zero-filled.
    """
    from collections import defaultdict

    groups: dict[tuple[str, ...], list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        key = tuple(str(record.get(field, "")) for field in (
            "study_area_id", "event_id", "station_or_cell_id", "evidence_class",
            "measurement_type", "source_id", "source_product", "source_version",
        ))
        groups[key].append(record)

    output: list[dict[str, Any]] = []
    for key, group in sorted(groups.items()):
        area, event_id, station, evidence, measurement, source_id, product, version = key
        ordered = sorted(group, key=lambda item: (
            item["timestamps_utc"]["period_start"],
            item["timestamps_utc"]["period_end"],
            item["rainfall_observation_id"],
        ))
        intervals: list[dict[str, Any]] = []
        errors: list[str] = []
        gaps: list[float] = []
        previous_end: datetime | None = None
        for item in ordered:
            start = datetime.fromisoformat(item["timestamps_utc"]["period_start"])
            end = datetime.fromisoformat(item["timestamps_utc"]["period_end"])
            if previous_end is not None:
                if start < previous_end:
                    errors.append(
                        f"overlapping accumulation intervals at {item['rainfall_observation_id']}"
                    )
                elif start > previous_end:
                    gaps.append((start - previous_end).total_seconds() / 3600)
            duration_h = (end - start).total_seconds() / 3600
            amount = item.get("rainfall_mm")
            quality = item.get("quality_status")
            usable = quality == "good" and amount is not None
            intervals.append({
                "rainfall_observation_id": item["rainfall_observation_id"],
                "period_start_utc": start.isoformat(),
                "period_end_utc": end.isoformat(),
                "observed_at_utc": item["timestamps_utc"]["observed_at"],
                "duration_hours": round(duration_h, 6),
                "rainfall_mm": amount,
                "mean_intensity_mm_per_hour": (
                    round(float(amount) / duration_h, 6) if usable and duration_h > 0 else None
                ),
                "quality_status": quality,
                "usable_for_forcing": usable,
            })
            previous_end = max(previous_end, end) if previous_end is not None else end

        gauge = evidence in {"field_gauge_observed", "agency_gauge_record"}
        all_good = all(item["usable_for_forcing"] for item in intervals)
        no_overlap = not errors
        blockers: list[str] = []
        if not gauge:
            blockers.append("non-point-gauge evidence is context only")
        if not all_good:
            blockers.append("one or more intervals are missing or not quality=good")
        if not no_overlap:
            blockers.append("overlapping accumulation intervals require source review")
        if gaps:
            blockers.append("temporal gaps require review; no zero-filling is permitted")
        forcing_eligible = not blockers
        output.append({
            "study_area_id": area,
            "event_id": event_id,
            "station_or_cell_id": station,
            "evidence_class": evidence,
            "measurement_type": measurement,
            "source_id": source_id,
            "source_product": product,
            "source_version": version,
            "source_url": ordered[0].get("source_url"),
            "latitude": ordered[0].get("latitude"),
            "longitude": ordered[0].get("longitude"),
            "spatial_support_type": ordered[0].get("spatial_support_type"),
            "spatial_resolution_km": ordered[0].get("spatial_resolution_km"),
            "series_role": "point_gauge_forcing_candidate" if gauge else "context_only",
            "forcing_eligible": forcing_eligible,
            "status": "qa_pass_candidate" if forcing_eligible else "blocked_or_context_only",
            "interval_count": len(intervals),
            "gap_count": len(gaps),
            "maximum_gap_hours": round(max(gaps), 6) if gaps else 0,
            "overlap_errors": errors,
            "blockers": blockers,
            "intervals": intervals,
            "limitations": [
                "No missing interval is filled with zero.",
                "No spatial interpolation or catchment-average rainfall is performed.",
                "Rainfall is not converted to runoff, inundation depth, velocity, or road passability.",
                "A QA-pass series still requires station metadata, representativeness, and provider-use review.",
            ],
        })
    return {
        "schema_version": "1.0",
        "series_count": len(output),
        "forcing_candidate_count": sum(item["forcing_eligible"] for item in output),
        "series": output,
    }


def audit_csv(input_path: Path) -> dict[str, Any]:
    with input_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError("Input CSV has no header row.")
        missing = [field for field in REQUIRED_FIELDS if field not in reader.fieldnames]
        if missing:
            raise ValueError(f"Input CSV is missing required columns: {missing}")
        return validate_rows(list(reader))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Rainfall CSV to audit")
    parser.add_argument("--output", type=Path, required=True, help="JSON audit report path")
    parser.add_argument("--strict", action="store_true",
                        help="Return exit code 1 when any row fails validation")
    parser.add_argument("--event-series-output", type=Path,
                        help="Optional JSON output for source-separated event intervals")
    args = parser.parse_args()
    result = audit_csv(args.input)
    report = {key: value for key, value in result.items() if key != "records"}
    report["input_file"] = str(args.input)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    if args.event_series_output:
        event_series = (build_event_series(result["records"]) if result["valid"] else {
            "schema_version": "1.0", "status": "blocked_invalid_input",
            "series_count": 0, "forcing_candidate_count": 0,
            "source_audit_errors": result["errors"], "series": [],
        })
        args.event_series_output.parent.mkdir(parents=True, exist_ok=True)
        args.event_series_output.write_text(
            json.dumps(event_series, indent=2, allow_nan=False) + "\n", encoding="utf-8"
        )
        print(f"Event series written: {args.event_series_output}")
    return 1 if args.strict and not result["valid"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
