#!/usr/bin/env python3
"""Fail-closed audit of independent healthcare-facility identity and status verification."""

from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data/validation/healthcare_facility_verification.csv"
DECISIONS = {"pending", "confirmed_match", "ambiguous", "unmatched", "rejected"}
SOURCE_TYPES = {
    "official_registry",
    "official_facility_page",
    "field_visit",
    "official_phone_confirmation",
    "municipal_record",
    "health_authority_record",
}
OPERATING = {"observed_open", "observed_closed", "unknown"}
PUBLIC_ACCESS = {"public", "restricted", "unknown"}
REQUIRED = {
    "record_id",
    "study_id",
    "osm_type",
    "osm_id",
    "osm_name",
    "osm_category",
    "registry_source",
    "registry_id",
    "registry_name",
    "registry_type",
    "match_method",
    "match_decision",
    "verification_source_1",
    "verification_source_1_type",
    "verification_source_1_authority",
    "verification_source_2",
    "verification_source_2_type",
    "verification_source_2_authority",
    "observed_operating_status",
    "public_access_status",
    "service_type_verified",
    "reviewer",
    "reviewed_at_utc",
    "limitations",
}


def parse_utc(value: str, field: str) -> None:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field} must be a valid ISO 8601 UTC timestamp") from exc
    offset = parsed.utcoffset()
    if offset is None or offset.total_seconds() != 0:
        raise ValueError(f"{field} must include a UTC timezone")


def audit_facilities(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {
            "schema_version": 1,
            "audit_type": "independent_healthcare_facility_verification",
            "status": "pending",
            "record_count": 0,
            "verified_match_count": 0,
            "errors": [],
            "limitations": [
                "No facility-level independent verification records have been supplied.",
                (
                    "An OSM feature, aggregate registry count, or name similarity "
                    "alone is not a verified facility."
                ),
            ],
        }

    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        missing = sorted(REQUIRED - set(reader.fieldnames or []))
        rows = list(reader)
    errors: list[str] = []
    if missing:
        errors.append("missing columns: " + ", ".join(missing))
    record_ids = [row.get("record_id", "").strip() for row in rows]
    if any(not value for value in record_ids):
        errors.append("every row requires a record_id")
    duplicates = sorted({value for value in record_ids if value and record_ids.count(value) > 1})
    if duplicates:
        errors.append("duplicate record_id values: " + ", ".join(duplicates))

    verified_osm: list[str] = []
    verified_registry: list[str] = []
    audited: list[dict[str, Any]] = []
    for line, row in enumerate(rows, start=2):
        prefix = f"line {line} ({row.get('record_id') or 'no id'})"
        issues: list[str] = []
        decision = row.get("match_decision", "").strip()
        if decision not in DECISIONS:
            issues.append(f"unsupported match_decision {decision!r}")
        for field in ("osm_type", "osm_id", "study_id"):
            if not row.get(field, "").strip():
                issues.append(f"{field} is required")
        for field in ("osm_latitude", "osm_longitude", "registry_latitude", "registry_longitude"):
            raw = row.get(field, "").strip()
            if raw:
                try:
                    value = float(raw)
                    limit = 90 if field.endswith("latitude") else 180
                    if not -limit <= value <= limit:
                        raise ValueError
                except ValueError:
                    issues.append(f"{field} must be a valid coordinate when supplied")
        if bool(row.get("osm_latitude", "").strip()) != bool(row.get("osm_longitude", "").strip()):
            issues.append("OSM latitude and longitude must be supplied together")
        if bool(row.get("registry_latitude", "").strip()) != bool(
            row.get("registry_longitude", "").strip()
        ):
            issues.append("registry latitude and longitude must be supplied together")

        if decision == "confirmed_match":
            if not row.get("registry_source", "").strip() or not row.get("registry_id", "").strip():
                issues.append("confirmed_match requires a named official registry and registry_id")
            if not row.get("registry_name", "").strip() or not row.get("registry_type", "").strip():
                issues.append("confirmed_match requires registry name and service type")
            first_type = row.get("verification_source_1_type", "").strip()
            second_type = row.get("verification_source_2_type", "").strip()
            if first_type not in SOURCE_TYPES or second_type not in SOURCE_TYPES:
                issues.append(
                    "confirmed_match requires two recognised independent evidence source types"
                )
            if first_type == second_type:
                issues.append("confirmed_match requires two distinct evidence source types")
            first_authority = row.get("verification_source_1_authority", "").strip().casefold()
            second_authority = row.get("verification_source_2_authority", "").strip().casefold()
            if not first_authority or not second_authority:
                issues.append("confirmed_match requires the issuing authority for both evidence sources")
            elif first_authority == second_authority:
                issues.append(
                    "confirmed_match requires evidence from two distinct issuing authorities; "
                    "two pages or record types from one authority are not independent"
                )
            if "field_visit" in {first_type, second_type}:
                if not row.get("field_visit_date", "").strip():
                    issues.append("field_visit evidence requires field_visit_date")
                if not row.get("field_visit_evidence_path", "").strip():
                    issues.append("field_visit evidence requires field_visit_evidence_path")
            if (
                not row.get("verification_source_1", "").strip()
                or not row.get("verification_source_2", "").strip()
            ):
                issues.append("confirmed_match requires two evidence references")
            if not row.get("match_method", "").strip():
                issues.append("confirmed_match requires a documented match method")
            if row.get("service_type_verified", "").strip().lower() != "true":
                issues.append("confirmed_match requires service_type_verified=true")
            if not row.get("reviewer", "").strip():
                issues.append("confirmed_match requires a named reviewer")
            try:
                parse_utc(row.get("reviewed_at_utc", "").strip(), "reviewed_at_utc")
            except ValueError as exc:
                issues.append(str(exc))
            if row.get("observed_operating_status", "").strip() not in OPERATING:
                issues.append(
                    "observed_operating_status must be observed_open, observed_closed, or unknown"
                )
            if row.get("public_access_status", "").strip() not in PUBLIC_ACCESS:
                issues.append("public_access_status must be public, restricted, or unknown")
            if row.get("observed_operating_status") in {"observed_open", "observed_closed"}:
                try:
                    parse_utc(
                        row.get("operating_status_observed_at_utc", "").strip(),
                        "operating_status_observed_at_utc",
                    )
                except ValueError as exc:
                    issues.append(str(exc))
            if row.get("field_visit_date", "").strip():
                if not row.get("field_visit_evidence_path", "").strip():
                    issues.append("field visit date requires a linked field evidence path")
            if row.get("capacity_value", "").strip():
                try:
                    capacity = float(row["capacity_value"])
                    if capacity < 0:
                        raise ValueError
                except ValueError:
                    issues.append("capacity_value must be a non-negative number")
                if (
                    not row.get("capacity_unit", "").strip()
                    or not row.get("capacity_source", "").strip()
                ):
                    issues.append("capacity requires both unit and source")
            if row.get("match_distance_m", "").strip():
                try:
                    if float(row["match_distance_m"]) < 0:
                        raise ValueError
                except ValueError:
                    issues.append("match_distance_m must be a non-negative number")
            osm_key = f"{row.get('osm_type')}:{row.get('osm_id')}"
            registry_key = f"{row.get('registry_source')}:{row.get('registry_id')}"
            verified_osm.append(osm_key)
            verified_registry.append(registry_key)
        elif decision in {"pending", "ambiguous", "unmatched", "rejected"}:
            if not row.get("limitations", "").strip():
                issues.append(f"{decision} records require explicit limitations")

        errors.extend(f"{prefix}: {issue}" for issue in issues)
        audited.append(
            {
                "record_id": row.get("record_id", ""),
                "study_id": row.get("study_id", ""),
                "match_decision": decision,
                "status": "invalid" if issues else "recorded",
                "errors": issues,
            }
        )

    for label, values in (("OSM feature", verified_osm), ("registry record", verified_registry)):
        duplicates = sorted({value for value in values if values.count(value) > 1})
        if duplicates:
            errors.append(f"confirmed matches reuse {label}(s): " + ", ".join(duplicates))

    verified = sum(
        row["match_decision"] == "confirmed_match" and row["status"] == "recorded"
        for row in audited
    )
    invalid = any(row["status"] == "invalid" for row in audited) or bool(errors)
    status = "fail" if invalid else ("pass" if rows and verified == len(rows) else "incomplete")
    return {
        "schema_version": 1,
        "audit_type": "independent_healthcare_facility_verification",
        "status": status,
        "input": str(path),
        "record_count": len(rows),
        "verified_match_count": verified,
        "decision_counts": {
            decision: sum(row.get("match_decision") == decision for row in rows)
            for decision in sorted(DECISIONS)
        },
        "records": audited,
        "errors": errors,
        "limitations": [
            (
                "A structurally valid confirmed match is not proof that a facility is "
                "currently open or offers emergency services."
            ),
            (
                "Current operating status requires a time-stamped direct observation "
                "or current authoritative source."
            ),
            (
                "Capacity is never inferred from facility type or name; any capacity "
                "value requires its own source and unit."
            ),
            (
                "The audit does not geocode addresses, decide ambiguous matches, or "
                "verify evidence references automatically."
            ),
            "OSM remains a discovery inventory, not an authoritative health-facility registry.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--facilities", type=Path, default=DEFAULT_INPUT)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "reports/facility_verification_audit/facility_verification_audit.json",
    )
    args = parser.parse_args()
    report = audit_facilities(args.facilities)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "status": report["status"],
                "record_count": report["record_count"],
                "verified_match_count": report["verified_match_count"],
                "errors": report["errors"],
            },
            indent=2,
        )
    )
    if report["status"] == "fail":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
