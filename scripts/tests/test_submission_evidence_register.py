from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audit_submission_evidence_register import audit_register  # noqa: E402


COLUMNS = [
    "claim_id", "claim", "permitted_wording", "evidence_class",
    "repository_evidence", "limitations", "submission_use",
]


def write_register(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def valid_row(**updates: str) -> dict[str, str]:
    row = {
        "claim_id": "E-001",
        "claim": "A test claim",
        "permitted_wording": "A mapped context is available",
        "evidence_class": "mapped_context",
        "repository_evidence": "docs/evidence.md; https://example.org/source",
        "limitations": "Not field verified",
        "submission_use": "Methods",
    }
    row.update(updates)
    return row


def test_valid_register_checks_local_paths_and_https_urls(tmp_path: Path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/evidence.md").write_text("evidence", encoding="utf-8")
    register = tmp_path / "evidence.csv"
    write_register(register, [valid_row()])
    result = audit_register(register, tmp_path)
    assert result["status"] == "pass"
    assert result["claim_count"] == 1
    assert result["repository_path_count"] == 1
    assert result["external_url_count"] == 1


def test_missing_repository_evidence_path_fails(tmp_path: Path):
    register = tmp_path / "evidence.csv"
    write_register(register, [valid_row(repository_evidence="scripts/not_here.py")])
    result = audit_register(register, tmp_path)
    assert result["status"] == "fail"
    assert any("do not exist" in error for error in result["errors"])


def test_duplicate_claim_ids_and_unknown_evidence_class_fail(tmp_path: Path):
    register = tmp_path / "evidence.csv"
    write_register(register, [
        valid_row(evidence_class="unverified_guess"),
        valid_row(),
    ])
    result = audit_register(register, tmp_path)
    assert result["status"] == "fail"
    assert any("duplicate claim_id" in error for error in result["errors"])
    assert any("unknown evidence_class" in error for error in result["errors"])


def test_non_https_external_evidence_url_fails(tmp_path: Path):
    register = tmp_path / "evidence.csv"
    write_register(register, [valid_row(repository_evidence="http://example.org/source")])
    result = audit_register(register, tmp_path)
    assert result["status"] == "fail"
    assert any("HTTPS" in error for error in result["errors"])


def test_missing_required_register_field_fails(tmp_path: Path):
    register = tmp_path / "evidence.csv"
    row = valid_row()
    row["limitations"] = ""
    write_register(register, [row])
    result = audit_register(register, tmp_path)
    assert result["status"] == "fail"
    assert any("limitations is blank" in error for error in result["errors"])
