from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audit_india_health_facility_registry import audit_registry  # noqa: E402


def row(**updates):
    result = {
        "nin": "1234567890", "hfr_id": "HFR-001",
        "facility_name": "Bhayli Primary Health Centre",
        "facility_type": "Primary Health Centre", "state": "Gujarat",
        "district": "Vadodara", "taluka": "Vadodara", "village": "Bhayli",
        "address": "", "latitude": "22.30", "longitude": "73.15",
        "source_updated_at": "", "source_status": "registered",
    }
    result.update(updates)
    return result


def test_scopes_to_exact_admin_unit_and_marks_locality_as_text_only():
    output, summary = audit_registry(
        [row(), row(nin="0987654321", village="Other village", facility_name="Other")],
        district="Vadodara", taluka="Vadodara",
    )
    assert len(output) == 2
    assert summary["rows_in_target_admin_scope"] == 2
    assert output[0]["locality_text_status"] == "textual_locality_candidate"
    assert output[1]["locality_text_status"] == "not_confirmed_by_village_field"
    assert summary["automatic_matches_accepted"] == 0


def test_flags_duplicate_nin_and_invalid_coordinates():
    output, summary = audit_registry(
        [row(), row(hfr_id="HFR-002", latitude="999", longitude="bad")],
        district="Vadodara", taluka="Vadodara",
    )
    assert "duplicate_nin_in_extract" in output[0]["review_flags"]
    assert "missing_or_invalid_coordinates" in output[1]["review_flags"]
    assert summary["duplicate_nin_values"] == ["1234567890"]


def test_nin_and_hfr_ids_are_separate_and_missing_nin_is_flagged():
    output, _summary = audit_registry(
        [row(nin="", hfr_id="1234567890")],
        district="Vadodara", taluka="Vadodara",
    )
    assert output[0]["hfr_id"] == "1234567890"
    assert "missing_nin" in output[0]["review_flags"]


def test_admin_filter_is_case_insensitive_and_excludes_other_districts():
    output, summary = audit_registry(
        [row(state="GUJARAT"), row(district="Ahmedabad")],
        district="Vadodara", taluka="Vadodara",
    )
    assert len(output) == 1
    assert summary["source_rows_total"] == 2
