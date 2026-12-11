from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from reconcile_dghs_osm_facilities import (  # noqa: E402
    generate_match_candidates,
    write_outputs,
)


def dghs(
    facility_id: str,
    name: str,
    facility_type: str,
    *,
    district: str = "Dhaka",
    upazila: str = "Savar",
) -> dict[str, str]:
    return {
        "facility_id": facility_id,
        "facility_name": name,
        "facility_name_en": "",
        "facility_name_bn": "",
        "facility_type": facility_type,
        "district": district,
        "upazila": upazila,
        "active_status": "Active",
    }


def osm(
    feature_id: int,
    name: str,
    amenity: str,
    *,
    healthcare: str = "",
    code: str = "",
    district: str = "",
    upazila: str = "",
) -> dict:
    properties = {"name": name, "amenity": amenity, "healthcare": healthcare}
    if code:
        properties["dghs:code"] = code
    if district:
        properties["addr:district"] = district
    if upazila:
        properties["addr:upazila"] = upazila
    return {"type": "Feature", "id": feature_id, "properties": properties, "geometry": None}


def run(registry: list[dict], features: list[dict]):
    return generate_match_candidates(
        registry,
        features,
        district_value="Dhaka",
        upazila_value="Savar",
    )


def test_exact_registry_code_is_a_candidate_not_an_accepted_match():
    rows, summary = run(
        [dghs("DGHS-001", "Savar UHC", "Upazila Health Complex")],
        [osm(1, "Savar Upazila Health Complex", "hospital", code="DGHS-001")],
    )
    assert len(rows) == 1
    assert rows[0]["match_method"] == "exact_registry_code"
    assert rows[0]["review_status"] == "manual_review_required"
    assert summary["automatic_matches_accepted"] == 0
    assert summary["manual_review_required"] is True


def test_exact_name_candidate_requires_compatible_service_type():
    rows, _summary = run(
        [dghs("DGHS-002", "Savar General Hospital", "Private Hospital / Clinic")],
        [osm(2, "Savar General Hospital", "hospital")],
    )
    assert rows[0]["match_method"] == "exact_name_and_compatible_type"


def test_fuzzy_name_candidate_is_kept_for_manual_review():
    rows, _summary = run(
        [dghs("DGHS-003", "Savar Upazila Health Complex", "Upazila Health Complex")],
        [osm(3, "Savar Upazilla Health Complex", "hospital")],
    )
    assert rows[0]["match_method"] == "fuzzy_name_and_compatible_type"
    assert rows[0]["name_similarity"] >= 0.90
    assert rows[0]["review_status"] == "manual_review_required"


def test_multiple_osm_candidates_are_flagged_as_ambiguous():
    rows, _summary = run(
        [dghs("DGHS-004", "Savar General Hospital", "Private Hospital / Clinic")],
        [
            osm(4, "Savar General Hospital", "hospital"),
            osm(5, "Savar General Hospital", "hospital"),
        ],
    )
    assert len(rows) == 2
    assert {row["review_status"] for row in rows} == {"ambiguous_multiple_candidates"}


def test_facility_type_mismatch_is_not_proposed():
    rows, summary = run(
        [dghs("DGHS-005", "Savar Diagnostic Centre", "Consultancy & Diagnostic Center")],
        [osm(6, "Savar Diagnostic Centre", "hospital")],
    )
    assert rows[0]["match_method"] == "no_candidate"
    assert summary["registry_records_with_candidates"] == 0


def test_non_care_dghs_types_are_not_added_as_healthcare_destinations():
    rows, summary = run(
        [dghs("DGHS-006", "Savar Training Institute", "Training Institute")],
        [osm(7, "Savar Training Institute", "hospital")],
    )
    assert rows[0]["match_method"] == "excluded_non_care_or_unclassified_type"
    assert summary["registry_records_excluded_non_care_or_unclassified"] == 1


def test_explicit_osm_admin_mismatch_is_excluded():
    rows, _summary = run(
        [dghs("DGHS-007", "Savar General Hospital", "Private Hospital / Clinic")],
        [
            osm(
                8,
                "Savar General Hospital",
                "hospital",
                district="Gazipur",
                upazila="Savar",
            )
        ],
    )
    assert rows[0]["match_method"] == "no_candidate"


def test_generic_name_only_does_not_create_false_match():
    rows, _summary = run(
        [dghs("DGHS-008", "Community Clinic", "Community Clinic")],
        [osm(9, "Community Clinic", "clinic")],
    )
    assert rows[0]["match_method"] == "no_candidate"


def test_registry_is_filtered_to_exact_target_admin_unit():
    rows, summary = run(
        [
            dghs("DGHS-009", "Savar General Hospital", "Private Hospital / Clinic"),
            dghs(
                "DGHS-010",
                "Other District Hospital",
                "Private Hospital / Clinic",
                district="Gazipur",
            ),
        ],
        [osm(10, "Savar General Hospital", "hospital")],
    )
    assert summary["registry_rows_total"] == 2
    assert summary["registry_rows_in_target_admin_unit"] == 1
    assert {row["dghs_facility_id"] for row in rows} == {"DGHS-009"}



def test_exact_registry_code_type_conflict_is_preserved_for_review():
    rows, _summary = run(
        [dghs("DGHS-011", "Savar Diagnostic Centre", "Consultancy & Diagnostic Center")],
        [osm(11, "Savar Diagnostic Centre", "hospital", code="DGHS-011")],
    )
    assert rows[0]["match_method"] == "exact_registry_code_type_mismatch"
    assert rows[0]["service_type_compatible"] is False
    assert rows[0]["review_status"] == "manual_type_review_required"


def test_exact_registry_code_admin_conflict_is_preserved_for_review():
    rows, _summary = run(
        [dghs("DGHS-012", "Savar General Hospital", "Private Hospital / Clinic")],
        [
            osm(
                12,
                "Savar General Hospital",
                "hospital",
                code="DGHS-012",
                district="Gazipur",
                upazila="Savar",
            )
        ],
    )
    assert rows[0]["match_method"] == "exact_registry_code"
    assert rows[0]["osm_admin_match"] == "mismatch"
    assert rows[0]["review_status"] == "exact_code_admin_mismatch_review_required"


def test_csv_writer_handles_mixed_candidate_and_unmatched_rows(tmp_path: Path):
    registry = [
        dghs("DGHS-013", "Savar General Hospital", "Private Hospital / Clinic"),
        dghs("DGHS-014", "No matching facility name", "Private Hospital / Clinic"),
    ]
    features = [osm(13, "Savar General Hospital", "hospital")]
    rows, summary = run(registry, features)
    registry_path = tmp_path / "dghs.csv"
    osm_path = tmp_path / "osm.geojson"
    registry_path.write_text("facility_id\nDGHS-013\n", encoding="utf-8")
    osm_path.write_text(json.dumps({"type": "FeatureCollection", "features": features}), encoding="utf-8")
    write_outputs(
        rows,
        summary,
        registry_path=registry_path,
        osm_path=osm_path,
        output_dir=tmp_path / "out",
    )
    with (tmp_path / "out/dghs_osm_facility_match_candidates.csv").open(
        encoding="utf-8", newline=""
    ) as stream:
        output_rows = list(csv.DictReader(stream))
    assert len(output_rows) == 2
    assert output_rows[0]["match_method"] == "exact_name_and_compatible_type"
    assert output_rows[1]["match_method"] == "no_candidate"
