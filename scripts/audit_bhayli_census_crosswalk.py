#!/usr/bin/env python3
"""Validate the Bhayli Census 2011 ward crosswalk without inventing population data."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path
from typing import Any

EXPECTED = {
    "source_id": "CENSUS_INDIA_PCA_TV_2419",
    "census_year": "2011",
    "catalog_id": "PC11_PCA-TV-2419",
    "area_name": "Bhayli (OG) Ward 26",
    "geographic_level": "Ward",
    "full_census_location_code": "24 486 03898 802596 0026",
    "rural_mdds_code": "519925",
}
FIELDS = [
    *EXPECTED, "producer", "workbook_name", "households", "population_total",
    "population_male", "population_female", "workbook_archived", "workbook_sha256",
    "project_circle_spatial_match", "benchmark_status", "notes",
]
POPULATION_FIELDS = ("households", "population_total", "population_male", "population_female")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_crosswalk(rows: list[dict[str, str]]) -> dict[str, Any]:
    errors: list[str] = []
    if len(rows) != 1:
        errors.append(f"expected exactly one Bhayli ward record; found {len(rows)}")
    if not rows:
        return {"schema_version": 1, "status": "invalid", "errors": errors}
    row = rows[0]
    missing = sorted(set(FIELDS) - set(row))
    if missing:
        errors.append(f"missing columns: {', '.join(missing)}")
    for field, expected in EXPECTED.items():
        if field in row and row[field].strip() != expected:
            errors.append(f"{field} must exactly equal {expected!r}")

    archived = row.get("workbook_archived", "").strip().casefold() == "true"
    digest = row.get("workbook_sha256", "").strip()
    if digest and not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
        errors.append("workbook_sha256 must be a 64-character hexadecimal SHA-256")
    populated: dict[str, int] = {}
    for field in POPULATION_FIELDS:
        raw = row.get(field, "").strip()
        if not raw:
            continue
        try:
            value = int(raw)
        except ValueError:
            errors.append(f"{field} must be a non-negative integer when supplied")
            continue
        if value < 0:
            errors.append(f"{field} must be a non-negative integer when supplied")
        else:
            populated[field] = value

    has_population = bool(populated)
    if has_population and not archived:
        errors.append("population/household values require workbook_archived=true")
    if has_population and not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
        errors.append("population/household values require the archived workbook SHA-256")
    if has_population and not row.get("benchmark_status", "").strip() == "verified_official_workbook_extraction":
        errors.append("populated values require benchmark_status=verified_official_workbook_extraction")
    if "population_male" in populated and "population_female" in populated and "population_total" in populated:
        if populated["population_male"] + populated["population_female"] != populated["population_total"]:
            errors.append("population_male + population_female must equal population_total")
    if not has_population and row.get("benchmark_status", "").strip() != "pending_official_workbook_extraction":
        errors.append("empty population fields require pending_official_workbook_extraction")
    if row.get("project_circle_spatial_match", "").strip().casefold() not in {"", "pending", "matched", "not_matched"}:
        errors.append("project_circle_spatial_match must be pending, matched, not_matched, or blank")

    return {
        "schema_version": 1,
        "audit_type": "bhayli_census_2011_crosswalk_integrity",
        "status": "valid" if not errors else "invalid",
        "record_count": len(rows),
        "administrative_identity": "confirmed_catalog_crosswalk" if not errors else "requires_review",
        "population_values_present": has_population,
        "spatial_match_status": row.get("project_circle_spatial_match", "not supplied").strip() or "pending",
        "errors": errors,
        "limitations": [
            "This validates record integrity, not the authenticity of the source workbook.",
            "A workbook checksum does not prove that the extracted row or values are correct.",
            "A ward-to-study-circle spatial match requires independent boundary evidence.",
            "A valid crosswalk is not a census-calibrated 2025 population estimate.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--crosswalk-csv", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with args.crosswalk_csv.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        rows = list(reader)
        missing = sorted(set(FIELDS) - set(reader.fieldnames or []))
    result = validate_crosswalk(rows)
    if missing:
        result["errors"].append(f"missing columns: {', '.join(missing)}")
        result["status"] = "invalid"
    result["input"] = {"path": str(args.crosswalk_csv), "sha256": sha256(args.crosswalk_csv)}
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "bhayli_census_crosswalk_audit.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({"status": result["status"], "errors": result["errors"]}, indent=2))
    if result["status"] != "valid":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
