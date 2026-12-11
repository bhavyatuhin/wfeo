#!/usr/bin/env python3
"""Audit submission evidence-register completeness and repository traceability."""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

REQUIRED_COLUMNS = (
    "claim_id",
    "claim",
    "permitted_wording",
    "evidence_class",
    "repository_evidence",
    "limitations",
    "submission_use",
)
ALLOWED_CLASSES = {
    "context",
    "mapped_context",
    "modelled_scenario",
    "terrain_derived_screening",
    "evidence_gap",
    "synthetic_demonstration",
    "proposed_design",
    "software_verification",
    "documentary_context",
    "reported_event_context",
    "media_reported_event",
    "media_reported_area_level",
    "media_reported_context",
    "official_station_metadata",
}
REPOSITORY_PATH = re.compile(
    r"(?:data|docs|scripts|frontend|submission|reports|backend)/[A-Za-z0-9_./-]+"
)
URL = re.compile(r"https?://[^\s;,)]+")
TRAILING_PUNCTUATION = ".,:;)]}"


def audit_register(register_path: Path, repository_root: Path) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    with register_path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        columns = reader.fieldnames or []
        missing_columns = sorted(set(REQUIRED_COLUMNS) - set(columns))
        if missing_columns:
            errors.append(f"missing required columns: {', '.join(missing_columns)}")
        rows = list(reader)

    if not rows:
        errors.append("evidence register contains no claim rows")
    ids: list[str] = []
    audited_rows: list[dict[str, Any]] = []
    for line_number, row in enumerate(rows, start=2):
        claim_id = (row.get("claim_id") or "").strip()
        if not claim_id:
            errors.append(f"line {line_number}: missing claim_id")
        else:
            ids.append(claim_id)
        for field in REQUIRED_COLUMNS[1:]:
            if not (row.get(field) or "").strip():
                errors.append(f"line {line_number} ({claim_id or 'unknown'}): {field} is blank")

        evidence_class = (row.get("evidence_class") or "").strip()
        if evidence_class and evidence_class not in ALLOWED_CLASSES:
            errors.append(f"line {line_number} ({claim_id}): unknown evidence_class {evidence_class!r}")

        evidence_text = row.get("repository_evidence") or ""
        local_paths = [
            match.group(0).rstrip(TRAILING_PUNCTUATION)
            for match in REPOSITORY_PATH.finditer(evidence_text)
        ]
        missing_paths = [
            path for path in local_paths
            if not (repository_root / path).exists()
        ]
        if missing_paths:
            errors.append(
                f"line {line_number} ({claim_id}): repository evidence path(s) do not exist: "
                + ", ".join(missing_paths)
            )
        urls = [match.group(0).rstrip(TRAILING_PUNCTUATION) for match in URL.finditer(evidence_text)]
        invalid_urls = [value for value in urls if urlparse(value).scheme != "https" or not urlparse(value).netloc]
        if invalid_urls:
            errors.append(
                f"line {line_number} ({claim_id}): evidence URL(s) must be valid HTTPS URLs: "
                + ", ".join(invalid_urls)
            )
        if evidence_class in {"modelled_scenario", "terrain_derived_screening", "synthetic_demonstration"} and not (row.get("limitations") or "").strip():
            errors.append(f"line {line_number} ({claim_id}): model/synthetic evidence requires explicit limitations")

        audited_rows.append({
            "claim_id": claim_id,
            "evidence_class": evidence_class,
            "repository_paths": local_paths,
            "repository_paths_missing": missing_paths,
            "external_urls": urls,
        })

    duplicates = sorted({claim_id for claim_id in ids if ids.count(claim_id) > 1})
    if duplicates:
        errors.append(f"duplicate claim_id values: {', '.join(duplicates)}")

    class_counts: dict[str, int] = {}
    for row in audited_rows:
        key = row["evidence_class"] or "<blank>"
        class_counts[key] = class_counts.get(key, 0) + 1

    return {
        "schema_version": 1,
        "audit_type": "submission_evidence_register_traceability",
        "status": "pass" if not errors else "fail",
        "register_path": str(register_path),
        "claim_count": len(rows),
        "evidence_class_counts": dict(sorted(class_counts.items())),
        "repository_path_count": sum(len(row["repository_paths"]) for row in audited_rows),
        "external_url_count": sum(len(row["external_urls"]) for row in audited_rows),
        "claims": audited_rows,
        "errors": errors,
        "warnings": warnings,
        "limitations": [
            "A passing audit checks register structure and local path existence, not whether a cited source truly supports a claim.",
            "External URLs are syntax-checked only; source availability, publication details and factual interpretation need human review.",
            "This audit does not establish scientific validity, field verification or competition eligibility.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--register",
        type=Path,
        default=Path("submission/evidence_register.csv"),
    )
    parser.add_argument("--repository-root", type=Path, default=Path("."))
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("reports/submission_evidence_register_audit"),
    )
    args = parser.parse_args()
    result = audit_register(args.register, args.repository_root)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "audit.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    summary = [
        "# Submission evidence-register audit",
        "",
        f"- **Status:** {result['status'].upper()}",
        f"- Claims: {result['claim_count']}",
        f"- Local evidence paths checked: {result['repository_path_count']}",
        f"- External URLs syntax-checked: {result['external_url_count']}",
        "",
        "## Evidence classes",
        "",
    ]
    summary.extend(
        f"- {name}: {count}"
        for name, count in result["evidence_class_counts"].items()
    )
    summary.extend(["", "## Errors", ""])
    summary.extend(f"- {error}" for error in result["errors"] or ["None."])
    summary.extend(["", "## Scope limits", ""])
    summary.extend(f"- {item}" for item in result["limitations"])
    (args.output / "audit.md").write_text("\n".join(summary) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": result["status"],
        "claim_count": result["claim_count"],
        "errors": result["errors"],
    }, indent=2))
    if result["status"] != "pass":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
