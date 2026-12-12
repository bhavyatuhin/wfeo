from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from audit_facility_verification import audit_facilities  # noqa: E402

FIELDS = [
    "record_id",
    "study_id",
    "osm_type",
    "osm_id",
    "osm_name",
    "osm_category",
    "osm_latitude",
    "osm_longitude",
    "registry_source",
    "registry_id",
    "registry_name",
    "registry_type",
    "registry_status",
    "registry_latitude",
    "registry_longitude",
    "match_method",
    "match_distance_m",
    "match_decision",
    "verification_source_1",
    "verification_source_1_type",
    "verification_source_1_authority",
    "verification_source_2",
    "verification_source_2_type",
    "verification_source_2_authority",
    "field_visit_date",
    "field_visit_evidence_path",
    "observed_operating_status",
    "operating_status_observed_at_utc",
    "public_access_status",
    "service_type_verified",
    "capacity_value",
    "capacity_unit",
    "capacity_source",
    "reviewer",
    "reviewed_at_utc",
    "limitations",
    "notes",
]


def write_rows(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def base_row(**values: str) -> dict[str, str]:
    row = {field: "" for field in FIELDS}
    row.update(
        {
            "record_id": "facility-1",
            "study_id": "savar",
            "osm_type": "way",
            "osm_id": "123",
            "match_decision": "pending",
            "limitations": "Awaiting official registry record.",
        }
    )
    row.update(values)
    return row


def verified_row(**values: str) -> dict[str, str]:
    row = base_row(
        registry_source="DGHS",
        registry_id="DGHS-001",
        registry_name="Example Health Centre",
        registry_type="community clinic",
        match_method="exact registry identifier and locality",
        match_decision="confirmed_match",
        verification_source_1="https://health.gov.example/record/1",
        verification_source_1_type="official_registry",
        verification_source_1_authority="District Health Authority",
        verification_source_2="evidence/site-confirmation-1.pdf",
        verification_source_2_type="field_visit",
        verification_source_2_authority="Independent field reviewer",
        field_visit_date="2026-12-11",
        field_visit_evidence_path="evidence/site-confirmation-1.pdf",
        observed_operating_status="unknown",
        public_access_status="unknown",
        service_type_verified="true",
        reviewer="reviewer-1",
        reviewed_at_utc="2026-12-12T08:00:00Z",
        limitations="Capacity and current operating status not verified.",
    )
    row.update(values)
    return row


def test_no_facility_records_remain_pending(tmp_path: Path):
    result = audit_facilities(tmp_path / "not-collected.csv")
    assert result["status"] == "pending"
    assert result["verified_match_count"] == 0


def test_candidate_name_similarity_cannot_be_a_confirmed_match(tmp_path: Path):
    path = tmp_path / "facilities.csv"
    write_rows(path, [base_row(match_decision="confirmed_match", osm_name="Clinic")])
    result = audit_facilities(path)
    assert result["status"] == "fail"
    assert any("registry_id" in error for error in result["errors"])
    assert any("two recognised independent evidence" in error for error in result["errors"])


def test_valid_record_requires_two_independent_source_types(tmp_path: Path):
    path = tmp_path / "facilities.csv"
    write_rows(path, [verified_row()])
    result = audit_facilities(path)
    assert result["status"] == "pass"
    assert result["verified_match_count"] == 1


def test_two_records_from_same_authority_are_not_independent(tmp_path: Path):
    path = tmp_path / "facilities.csv"
    row = verified_row(
        verification_source_2="https://health.gov.example/dashboard/1",
        verification_source_2_type="health_authority_record",
        verification_source_2_authority="District Health Authority",
        field_visit_date="",
        field_visit_evidence_path="",
    )
    write_rows(path, [row])
    result = audit_facilities(path)
    assert result["status"] == "fail"
    assert any("two distinct issuing authorities" in error for error in result["errors"])


def test_duplicate_registry_match_is_rejected(tmp_path: Path):
    path = tmp_path / "facilities.csv"
    first = verified_row()
    second = verified_row(record_id="facility-2", osm_id="456")
    write_rows(path, [first, second])
    result = audit_facilities(path)
    assert result["status"] == "fail"
    assert any("reuse registry record" in error for error in result["errors"])


def test_current_operating_status_requires_timestamp(tmp_path: Path):
    path = tmp_path / "facilities.csv"
    write_rows(path, [verified_row(observed_operating_status="observed_open")])
    result = audit_facilities(path)
    assert result["status"] == "fail"
    assert any("operating_status_observed_at_utc" in error for error in result["errors"])


def test_archived_remote_candidates_are_not_promoted_to_verified(tmp_path: Path):
    repository_root = Path(__file__).resolve().parents[2]
    candidate_file = repository_root / "data/validation/healthcare_facility_verification.csv"
    result = audit_facilities(candidate_file)
    assert result["status"] == "incomplete"
    assert result["record_count"] == 3
    assert result["verified_match_count"] == 0
