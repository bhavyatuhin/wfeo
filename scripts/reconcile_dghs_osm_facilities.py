#!/usr/bin/env python3
"""Generate conservative DGHS-to-OSM facility match candidates for manual review."""

from __future__ import annotations

import argparse
import csv
import difflib
import hashlib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

from facility_taxonomy import classify_osm_healthcare_tags

OSM_CODE_FIELDS = ("dghs:code", "healthcare:ref", "facility_code", "operator:ref", "ref")
GENERIC_NAMES = {
    "blood bank",
    "clinic",
    "community clinic",
    "diagnostic centre",
    "diagnostic center",
    "health centre",
    "health center",
    "hospital",
    "pharmacy",
}
HOSPITAL_TYPES = {
    "medical college",
    "20 bed hospital",
    "20-bed hospital",
    "upazila health complex",
    "private hospital clinic",
    "ngo hospital clinic",
    "combined military hospital",
}
PRIMARY_CARE_TYPES = {
    "union health sub center",
    "union health sub centre",
    "community clinic",
    "union health center",
    "union health centre",
}
DIAGNOSTIC_TYPES = {
    "consultancy diagnostic center",
    "consultancy and diagnostic center",
    "consultancy diagnostic centre",
}
BLOOD_BANK_TYPES = {"blood bank"}
NON_CARE_TYPES = {"training institute", "other"}

OUTPUT_FIELDS = (
    "dghs_facility_id",
    "dghs_name",
    "dghs_type",
    "dghs_district",
    "dghs_upazila",
    "dghs_active_status",
    "osm_feature_id",
    "osm_name",
    "osm_category",
    "osm_amenity",
    "osm_healthcare",
    "osm_code_match",
    "service_type_compatible",
    "match_method",
    "name_similarity",
    "candidate_rank",
    "candidate_count_for_registry_record",
    "osm_admin_match",
    "review_status",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalize_text(value: Any) -> str:
    if value is None:
        return ""
    text = unicodedata.normalize("NFC", str(value)).casefold().strip()
    if text in {"", "none", "nan", "<na>"}:
        return ""
    chars = [
        " " if unicodedata.category(char).startswith(("P", "Z")) else char
        for char in text
    ]
    return re.sub(r"\s+", " ", "".join(chars)).strip()


def name_variants(record: dict[str, Any], fields: tuple[str, ...]) -> set[str]:
    return {
        normalized
        for field in fields
        if (normalized := normalize_text(record.get(field)))
    }


def name_similarity(left: str, right: str) -> float:
    if not left or not right:
        return 0.0
    sequence = difflib.SequenceMatcher(None, left, right).ratio()
    left_tokens, right_tokens = set(left.split()), set(right.split())
    token_score = (
        len(left_tokens & right_tokens) / len(left_tokens | right_tokens)
        if left_tokens and right_tokens else 0.0
    )
    return max(sequence, token_score)


def allowed_osm_categories(facility_type: Any) -> set[str]:
    normalized = normalize_text(facility_type)
    if normalized in NON_CARE_TYPES:
        return set()
    if normalized in HOSPITAL_TYPES:
        return {"hospital", "clinic"}
    if normalized in PRIMARY_CARE_TYPES:
        return {"clinic", "primary_care_centre", "doctor"}
    if normalized in DIAGNOSTIC_TYPES:
        return {"laboratory"}
    if normalized in BLOOD_BANK_TYPES:
        return {"blood_bank"}
    return set()


def _osm_record(feature: dict[str, Any]) -> dict[str, Any]:
    properties = feature.get("properties") or {}
    feature_id = feature.get("id", properties.get("id"))
    names = name_variants(
        properties,
        ("name", "name:en", "name:bn", "official_name", "alt_name"),
    )
    codes = {
        normalize_text(properties.get(field))
        for field in OSM_CODE_FIELDS
        if normalize_text(properties.get(field))
    }
    category = classify_osm_healthcare_tags(
        properties.get("amenity"),
        properties.get("healthcare"),
        properties.get("emergency"),
    )
    admin_values = {
        "district": {
            normalize_text(properties.get(field))
            for field in ("addr:district", "is_in:district")
            if normalize_text(properties.get(field))
        },
        "upazila": {
            normalize_text(properties.get(field))
            for field in ("addr:subdistrict", "addr:upazila", "is_in:subdistrict")
            if normalize_text(properties.get(field))
        },
    }
    return {
        "feature_id": str(feature_id) if feature_id is not None else "",
        "properties": properties,
        "names": names,
        "codes": codes,
        "category": category,
        "admin_values": admin_values,
    }


def generate_match_candidates(
    registry_rows: list[dict[str, Any]],
    osm_features: list[dict[str, Any]],
    *,
    district_value: str,
    upazila_value: str,
    id_field: str = "facility_id",
    name_fields: tuple[str, ...] = ("facility_name", "facility_name_en", "facility_name_bn"),
    type_field: str = "facility_type",
    district_field: str = "district",
    upazila_field: str = "upazila",
    active_field: str = "active_status",
    similarity_threshold: float = 0.90,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    target_district = normalize_text(district_value)
    target_upazila = normalize_text(upazila_value)
    if not target_district or not target_upazila:
        raise ValueError("Both target district and upazila values are required.")
    if not 0.0 < similarity_threshold <= 1.0:
        raise ValueError("similarity_threshold must be greater than 0 and at most 1.")

    target_rows = [
        row for row in registry_rows
        if normalize_text(row.get(district_field)) == target_district
        and normalize_text(row.get(upazila_field)) == target_upazila
    ]
    osm_records = [_osm_record(feature) for feature in osm_features]
    if not target_rows:
        raise ValueError("No DGHS records matched the exact target district/upazila filter.")

    output: list[dict[str, Any]] = []
    osm_candidate_use: Counter[str] = Counter()
    registry_with_candidates = 0
    non_care_excluded = 0

    for registry in target_rows:
        registry_id = str(registry.get(id_field, "")).strip()
        registry_names = name_variants(registry, name_fields)
        registry_type = registry.get(type_field, "")
        compatible_categories = allowed_osm_categories(registry_type)
        if not compatible_categories:
            non_care_excluded += 1

        registry_code = normalize_text(registry_id)
        candidates: list[dict[str, Any]] = []
        for osm in osm_records:
            props = osm["properties"]
            type_compatible = osm["category"] in compatible_categories
            code_match = bool(
                registry_code and registry_code in osm["codes"]
            )
            if not type_compatible and not code_match:
                continue
            district_tags = osm["admin_values"]["district"]
            upazila_tags = osm["admin_values"]["upazila"]
            if not district_tags and not upazila_tags:
                osm_admin_match = "not_tagged"
            elif (
                (district_tags and target_district not in district_tags)
                or (upazila_tags and target_upazila not in upazila_tags)
            ):
                osm_admin_match = "mismatch"
            elif district_tags and upazila_tags:
                osm_admin_match = "match"
            else:
                osm_admin_match = "partial_match"
            if osm_admin_match == "mismatch" and not code_match:
                continue

            similarities = [
                name_similarity(left, right)
                for left in registry_names
                for right in osm["names"]
            ]
            score = max(similarities, default=0.0)
            exact_name = score == 1.0
            generic_only = bool(registry_names) and registry_names.issubset(GENERIC_NAMES)
            if code_match:
                method = (
                    "exact_registry_code"
                    if type_compatible
                    else "exact_registry_code_type_mismatch"
                )
                score = 1.0
            elif not type_compatible:
                continue
            elif exact_name and not generic_only:
                method = "exact_name_and_compatible_type"
            elif (
                score >= similarity_threshold
                and max((len(name) for name in registry_names), default=0) >= 7
                and not generic_only
            ):
                method = "fuzzy_name_and_compatible_type"
            else:
                continue
            candidates.append({
                "dghs_facility_id": registry_id,
                "dghs_name": " | ".join(sorted(registry_names)),
                "dghs_type": str(registry_type),
                "dghs_district": str(registry.get(district_field, "")),
                "dghs_upazila": str(registry.get(upazila_field, "")),
                "dghs_active_status": str(registry.get(active_field, "")),
                "osm_feature_id": osm["feature_id"],
                "osm_name": " | ".join(sorted(osm["names"])),
                "osm_category": osm["category"],
                "osm_amenity": str(props.get("amenity", "")),
                "osm_healthcare": str(props.get("healthcare", "")),
                "osm_code_match": code_match,
                "service_type_compatible": type_compatible,
                "match_method": method,
                "name_similarity": round(score, 4),
                "osm_admin_match": osm_admin_match,
                "review_status": (
                    "manual_type_review_required"
                    if not type_compatible
                    else (
                        "exact_code_admin_mismatch_review_required"
                        if osm_admin_match == "mismatch"
                        else "manual_review_required"
                    )
                ),
            })

        candidates.sort(
            key=lambda item: (
                item["match_method"] != "exact_registry_code",
                -item["name_similarity"],
                item["osm_feature_id"],
            )
        )
        candidate_count = len(candidates)
        if candidate_count:
            registry_with_candidates += 1
            for rank, candidate in enumerate(candidates, start=1):
                candidate["candidate_rank"] = rank
                candidate["candidate_count_for_registry_record"] = candidate_count
                if candidate_count > 1:
                    candidate["review_status"] = "ambiguous_multiple_candidates"
                osm_candidate_use[candidate["osm_feature_id"]] += 1
            output.extend(candidates)
        else:
            output.append({
                "dghs_facility_id": registry_id,
                "dghs_name": " | ".join(sorted(registry_names)),
                "dghs_type": str(registry_type),
                "dghs_district": str(registry.get(district_field, "")),
                "dghs_upazila": str(registry.get(upazila_field, "")),
                "dghs_active_status": str(registry.get(active_field, "")),
                "osm_feature_id": "",
                "osm_name": "",
                "osm_category": "",
                "match_method": (
                    "excluded_non_care_or_unclassified_type"
                    if not compatible_categories else "no_candidate"
                ),
                "name_similarity": 0.0,
                "candidate_rank": 0,
                "candidate_count_for_registry_record": 0,
                "osm_admin_match": "not_evaluated",
                "review_status": (
                    "manual_type_review_required"
                    if not compatible_categories else "unmatched_registry_record"
                ),
            })

    for row in output:
        if row["osm_feature_id"] and osm_candidate_use[row["osm_feature_id"]] > 1:
            row["review_status"] = "shared_osm_candidate_multiple_registry_records"

    candidate_osm_ids = {row["osm_feature_id"] for row in output if row["osm_feature_id"]}
    summary = {
        "schema_version": 1,
        "study_id": "savar",
        "target_district": district_value,
        "target_upazila": upazila_value,
        "registry_rows_total": len(registry_rows),
        "registry_rows_in_target_admin_unit": len(target_rows),
        "registry_records_with_candidates": registry_with_candidates,
        "registry_records_without_candidates": sum(
            1 for row in output if row["review_status"] == "unmatched_registry_record"
        ),
        "registry_records_excluded_non_care_or_unclassified": non_care_excluded,
        "osm_feature_count": len(osm_records),
        "osm_features_with_candidates": len(candidate_osm_ids),
        "osm_features_without_candidates": len(osm_records) - len(candidate_osm_ids),
        "candidate_rows": sum(1 for row in output if row["osm_feature_id"]),
        "osm_candidates_reused": sum(1 for count in osm_candidate_use.values() if count > 1),
        "automatic_matches_accepted": 0,
        "manual_review_required": True,
        "matching_rules": [
            "Exact registry code candidates take precedence where a DGHS ID is present in OSM tags.",
            "Name candidates require a compatible service category.",
            "Generic names are not used for name-only matching.",
            "Fuzzy candidates require a minimum name length and configurable similarity threshold.",
            "OSM administrative tags that explicitly conflict with the target district/upazila are excluded.",
            "Every candidate remains unverified and requires manual review.",
        ],
        "limitations": [
            "This workflow does not geocode records or verify physical entrances.",
            "The OSM input is the committed study-area buffer extract, not a complete upazila inventory.",
            "Missing OSM administrative tags are not proof of administrative inclusion.",
            "A name or code candidate does not establish that a facility is operational, open to the public or capable of emergency care.",
            "DGHS active status must be checked against the detailed export and does not establish current capacity.",
        ],
    }
    return output, summary


def write_outputs(
    rows: list[dict[str, Any]],
    summary: dict[str, Any],
    *,
    registry_path: Path,
    osm_path: Path,
    output_dir: Path,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    summary["inputs"] = {
        "dghs_registry_csv": {"path": str(registry_path), "sha256": sha256(registry_path)},
        "osm_facility_geojson": {"path": str(osm_path), "sha256": sha256(osm_path)},
    }
    (output_dir / "dghs_osm_facility_match_audit.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    with (output_dir / "dghs_osm_facility_match_candidates.csv").open(
        "w", newline="", encoding="utf-8"
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=OUTPUT_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dghs-csv", type=Path, required=True)
    parser.add_argument("--osm-geojson", type=Path, required=True)
    parser.add_argument("--district-value", required=True)
    parser.add_argument("--upazila-value", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--id-field", default="facility_id")
    parser.add_argument("--name-field", default="facility_name")
    parser.add_argument("--name-en-field", default="facility_name_en")
    parser.add_argument("--name-bn-field", default="facility_name_bn")
    parser.add_argument("--type-field", default="facility_type")
    parser.add_argument("--district-field", default="district")
    parser.add_argument("--upazila-field", default="upazila")
    parser.add_argument("--active-field", default="active_status")
    parser.add_argument("--similarity-threshold", type=float, default=0.90)
    args = parser.parse_args()

    with args.dghs_csv.open(encoding="utf-8-sig", newline="") as stream:
        registry_rows = list(csv.DictReader(stream))
    geojson = json.loads(args.osm_geojson.read_text(encoding="utf-8"))
    osm_features = geojson.get("features", [])
    rows, summary = generate_match_candidates(
        registry_rows,
        osm_features,
        district_value=args.district_value,
        upazila_value=args.upazila_value,
        id_field=args.id_field,
        name_fields=(args.name_field, args.name_en_field, args.name_bn_field),
        type_field=args.type_field,
        district_field=args.district_field,
        upazila_field=args.upazila_field,
        active_field=args.active_field,
        similarity_threshold=args.similarity_threshold,
    )
    summary["study_id"] = "savar"
    write_outputs(
        rows, summary, registry_path=args.dghs_csv,
        osm_path=args.osm_geojson, output_dir=args.output,
    )
    print(json.dumps({
        "status": "candidate_audit_only_no_matches_accepted",
        "registry_records": summary["registry_rows_in_target_admin_unit"],
        "candidate_rows": summary["candidate_rows"],
        "manual_review_required": True,
        "output": str(args.output),
    }, indent=2))


if __name__ == "__main__":
    main()
