#!/usr/bin/env python3
"""Audit an official India health-facility registry extract for Bhayli-area review.

This is an intake/quality audit only. It does not certify a facility, geocode
addresses, spatially assign facilities to the study circle, or match OSM points.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path
from typing import Any

FIELDS = [
    "nin", "hfr_id", "facility_name", "facility_type", "state", "district",
    "taluka", "village", "address", "latitude", "longitude",
    "source_updated_at", "source_status",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def norm(value: Any) -> str:
    return str(value or "").strip().casefold()


def coordinate(value: Any, low: float, high: float) -> float | None:
    if str(value or "").strip() == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or not low <= number <= high:
        return None
    return number


def audit_registry(
    rows: list[dict[str, str]], *, district: str, taluka: str,
    state: str = "Gujarat", locality: str = "Bhayli",
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    scoped = [
        row for row in rows
        if norm(row.get("state")) == norm(state)
        and norm(row.get("district")) == norm(district)
        and norm(row.get("taluka")) == norm(taluka)
    ]
    nin_counts = Counter(norm(row.get("nin")) for row in scoped if norm(row.get("nin")))
    hfr_counts = Counter(norm(row.get("hfr_id")) for row in scoped if norm(row.get("hfr_id")))
    output: list[dict[str, Any]] = []
    for row in scoped:
        lat = coordinate(row.get("latitude"), -90, 90)
        lon = coordinate(row.get("longitude"), -180, 180)
        nin = str(row.get("nin", "")).strip()
        hfr_id = str(row.get("hfr_id", "")).strip()
        flags: list[str] = []
        if not nin:
            flags.append("missing_nin")
        elif not nin.isdigit() or len(nin) != 10:
            flags.append("nin_not_10_digit_numeric")
        elif nin_counts[norm(nin)] > 1:
            flags.append("duplicate_nin_in_extract")
        if hfr_id and hfr_counts[norm(hfr_id)] > 1:
            flags.append("duplicate_hfr_id_in_extract")
        if not str(row.get("facility_name", "")).strip():
            flags.append("missing_facility_name")
        if lat is None or lon is None:
            flags.append("missing_or_invalid_coordinates")
        if not str(row.get("facility_type", "")).strip():
            flags.append("missing_facility_type")
        locality_value = str(row.get("village", "")).strip()
        locality_status = (
            "textual_locality_candidate"
            if locality_value and norm(locality_value) == norm(locality)
            else "not_confirmed_by_village_field"
        )
        output.append({
            **{field: str(row.get(field, "") or "").strip() for field in FIELDS},
            "latitude_validated": lat,
            "longitude_validated": lon,
            "locality_text_status": locality_status,
            "review_flags": ";".join(flags) if flags else "no_basic_intake_flags",
            "review_status": "manual_geographic_and_registry_review_required",
        })
    summary = {
        "schema_version": 1,
        "audit_type": "official_registry_intake_quality_only",
        "target": {"state": state, "district": district, "taluka": taluka, "locality_hint": locality},
        "source_rows_total": len(rows),
        "rows_in_target_admin_scope": len(scoped),
        "rows_with_valid_coordinate_pair": sum(
            1 for row in output if row["latitude_validated"] is not None and row["longitude_validated"] is not None
        ),
        "rows_textually_labelled_as_locality": sum(
            1 for row in output if row["locality_text_status"] == "textual_locality_candidate"
        ),
        "rows_with_any_intake_flag": sum(1 for row in output if row["review_flags"] != "no_basic_intake_flags"),
        "unique_nin_count": len(nin_counts),
        "duplicate_nin_values": sorted(key for key, count in nin_counts.items() if count > 1),
        "duplicate_hfr_id_values": sorted(key for key, count in hfr_counts.items() if count > 1),
        "automatic_matches_accepted": 0,
        "limitations": [
            "A taluka-level filter is not a Bhayli locality or project-circle boundary match.",
            "A village/locality text label is only a candidate and does not establish point-in-polygon inclusion.",
            "Coordinates are range-checked only; positional accuracy and CRS provenance are not verified.",
            "NIN and HFR identifiers are retained as separate fields and must not be conflated.",
            "Registry presence does not prove current operation, public eligibility, staffing, capacity or emergency capability.",
            "No OSM-to-registry matches are made by this script.",
        ],
    }
    return output, summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry-csv", type=Path, required=True)
    parser.add_argument("--district", required=True)
    parser.add_argument("--taluka", required=True)
    parser.add_argument("--state", default="Gujarat")
    parser.add_argument("--locality", default="Bhayli")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with args.registry_csv.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    missing = sorted(set(FIELDS) - set(rows[0].keys())) if rows else []
    if missing:
        raise SystemExit(f"Registry CSV missing required template columns: {missing}")
    audited, summary = audit_registry(
        rows, district=args.district, taluka=args.taluka,
        state=args.state, locality=args.locality,
    )
    args.output.mkdir(parents=True, exist_ok=True)
    summary["input"] = {"path": str(args.registry_csv), "sha256": sha256(args.registry_csv)}
    (args.output / "india_facility_registry_audit.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    with (args.output / "india_facility_registry_review.csv").open(
        "w", newline="", encoding="utf-8"
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS + [
            "latitude_validated", "longitude_validated", "locality_text_status",
            "review_flags", "review_status",
        ])
        writer.writeheader()
        writer.writerows(audited)
    print(json.dumps({
        "status": "intake_audit_only_no_facilities_verified",
        "rows_in_target_admin_scope": summary["rows_in_target_admin_scope"],
        "output": str(args.output),
    }, indent=2))


if __name__ == "__main__":
    main()
