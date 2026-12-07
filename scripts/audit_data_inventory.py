#!/usr/bin/env python3
"""Create a reproducible inventory and verify hydrated Git LFS assets.

Inventory report schema v2 records exact byte-identical file groups; the audit must be rerun after new case-study outputs are committed.

Run: python scripts/audit_data_inventory.py --strict
Uses only the Python standard library. Git pointer metadata is read from HEAD;
working-tree bytes are hashed independently after Git LFS hydration.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

POINTER_VERSION = b"version https://git-lfs.github.com/spec/v1"
CSV_FIELDS = [
    "path", "area", "extension", "git_lfs", "expected_sha256",
    "expected_size_bytes", "worktree_size_bytes", "worktree_sha256", "status",
]


def run_git(root: Path, args: list[str], input_bytes: bytes | None = None) -> bytes:
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        input=input_bytes, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
    )
    if result.returncode:
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"git {' '.join(args)} failed: {detail}")
    return result.stdout


def parse_lfs_pointer(content: bytes) -> dict[str, Any] | None:
    """Parse a Git LFS v1 pointer, returning its SHA-256 and declared size."""
    lines = content.splitlines()
    if not lines or lines[0].strip() != POINTER_VERSION:
        return None
    oid = None
    size = None
    for line in lines[1:]:
        if line.startswith(b"oid sha256:"):
            oid = line.split(b":", 1)[1].decode("ascii", errors="strict")
        elif line.startswith(b"size "):
            try:
                size = int(line.split(b" ", 1)[1])
            except (ValueError, IndexError):
                return None
    if (oid is None or len(oid) != 64
            or any(char not in "0123456789abcdef" for char in oid)
            or size is None or size < 0):
        return None
    return {"sha256": oid, "size_bytes": size}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def inspect_asset(path: Path, expected_pointer: dict[str, Any] | None, is_lfs: bool) -> dict[str, Any]:
    """Inspect one working-tree file against the pointer stored in Git."""
    row: dict[str, Any] = {
        "worktree_size_bytes": None,
        "worktree_sha256": None,
        "expected_sha256": expected_pointer["sha256"] if expected_pointer else None,
        "expected_size_bytes": expected_pointer["size_bytes"] if expected_pointer else None,
        "git_lfs": bool(is_lfs),
    }
    if not path.is_file():
        row["status"] = "missing_from_worktree"
        return row

    row["worktree_size_bytes"] = path.stat().st_size
    with path.open("rb") as stream:
        prefix = stream.read(512)
    if parse_lfs_pointer(prefix) is not None:
        row["status"] = (
            "lfs_pointer_not_hydrated" if is_lfs else "unexpected_lfs_pointer"
        )
        return row
    if is_lfs and expected_pointer is None:
        row["status"] = "lfs_pointer_metadata_missing"
        return row

    actual_hash = sha256_file(path)
    row["worktree_sha256"] = actual_hash
    if expected_pointer is None:
        row["status"] = "verified_non_lfs"
    elif row["worktree_size_bytes"] != expected_pointer["size_bytes"]:
        row["status"] = "lfs_size_mismatch"
    elif actual_hash != expected_pointer["sha256"]:
        row["status"] = "lfs_sha256_mismatch"
    else:
        row["status"] = "verified_lfs"
    return row


def tracked_data_paths(root: Path) -> list[str]:
    raw = run_git(root, ["ls-files", "-z", "--", "data"])
    paths = [
        item.decode("utf-8", errors="surrogateescape")
        for item in raw.split(b"\0") if item
    ]
    return sorted(path for path in paths if not path.endswith("/.gitkeep") and path != "data/.gitkeep")


def lfs_attributes(root: Path, paths: list[str]) -> set[str]:
    if not paths:
        return set()
    payload = ("\n".join(paths) + "\n").encode("utf-8", errors="surrogateescape")
    raw = run_git(root, ["check-attr", "--stdin", "filter"], payload)
    result: set[str] = set()
    for line in raw.decode("utf-8", errors="surrogateescape").splitlines():
        parts = line.rsplit(": ", 2)
        if len(parts) == 3 and parts[1] == "filter" and parts[2] == "lfs":
            result.add(parts[0])
    return result


def git_lfs_pointer(root: Path, rel_path: str) -> dict[str, Any] | None:
    return parse_lfs_pointer(run_git(root, ["show", f"HEAD:{rel_path}"]))


def classify_area(rel_path: str) -> str:
    if rel_path.startswith("data/raw/"):
        return "raw"
    if rel_path.startswith("data/processed/"):
        return "processed"
    if rel_path.startswith("data/boundaries/"):
        return "boundaries"
    if rel_path.startswith("data/interim"):
        return "interim"
    return "other"


def find_duplicate_groups(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return exact byte-identical file groups; this is not archive-content deduplication."""
    groups: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        digest = row.get("worktree_sha256")
        if digest:
            groups.setdefault(digest, []).append(row)
    duplicates = []
    for digest, members in sorted(groups.items()):
        if len(members) > 1:
            duplicates.append({
                "sha256": digest,
                "size_bytes": members[0].get("worktree_size_bytes"),
                "paths": sorted(member["path"] for member in members),
            })
    return duplicates


def inventory(root: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    paths = tracked_data_paths(root)
    lfs_paths = lfs_attributes(root, paths)
    rows: list[dict[str, Any]] = []
    for rel_path in paths:
        is_lfs = rel_path in lfs_paths
        expected = git_lfs_pointer(root, rel_path) if is_lfs else None
        inspected = inspect_asset(root / rel_path, expected, is_lfs)
        suffix = Path(rel_path).suffix.lower()
        rows.append({
            "path": rel_path,
            "area": classify_area(rel_path),
            "extension": suffix or "[no extension]",
            **inspected,
        })

    statuses = Counter(row["status"] for row in rows)
    areas = Counter(row["area"] for row in rows)
    duplicates = find_duplicate_groups(rows)
    commit = run_git(root, ["rev-parse", "HEAD"]).decode().strip()
    summary = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "repository_commit": commit,
        "tracked_data_files": len(rows),
        "files_by_area": dict(sorted(areas.items())),
        "git_lfs_tracked_files": sum(1 for row in rows if row["git_lfs"]),
        "status_counts": dict(sorted(statuses.items())),
        "lfs_verified": statuses.get("verified_lfs", 0),
        "lfs_not_hydrated": statuses.get("lfs_pointer_not_hydrated", 0),
        "lfs_hash_mismatches": statuses.get("lfs_sha256_mismatch", 0),
        "lfs_size_mismatches": statuses.get("lfs_size_mismatch", 0),
        "lfs_metadata_missing": statuses.get("lfs_pointer_metadata_missing", 0),
        "missing_from_worktree": statuses.get("missing_from_worktree", 0),
        "non_lfs_files_hashed": statuses.get("verified_non_lfs", 0),
        "exact_duplicate_groups": len(duplicates),
        "files_in_exact_duplicate_groups": sum(len(group["paths"]) for group in duplicates),
        "exact_duplicates": duplicates,
        "strict_pass": all(row["status"] in {"verified_lfs", "verified_non_lfs"} for row in rows),
        "verification_note": (
            "An LFS object is verified only when hydrated working-tree bytes match both "
            "the Git pointer's declared size and SHA-256. A pointer stub is not verified."
        ),
    }
    return rows, summary


def write_outputs(output_dir: Path, rows: list[dict[str, Any]], summary: dict[str, Any]) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "data_inventory.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows({key: row.get(key) for key in CSV_FIELDS} for row in rows)
    (output_dir / "data_inventory_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )

    lines = [
        "# Data inventory and Git LFS integrity report",
        "",
        f"- Generated (UTC): {summary['generated_utc']}",
        f"- Repository commit: {summary['repository_commit']}",
        f"- Tracked data files: **{summary['tracked_data_files']}**",
        f"- Git LFS tracked files: **{summary['git_lfs_tracked_files']}**",
        f"- LFS objects verified: **{summary['lfs_verified']}**",
        f"- LFS pointers not hydrated: **{summary['lfs_not_hydrated']}**",
        f"- LFS hash mismatches: **{summary['lfs_hash_mismatches']}**",
        f"- LFS size mismatches: **{summary['lfs_size_mismatches']}**",
        f"- Missing from working tree: **{summary['missing_from_worktree']}**",
        f"- Strict verification: **{'PASS' if summary['strict_pass'] else 'FAIL'}**",
        "",
        "## Files by area",
        "",
        "| Area | Tracked files |",
        "|---|---:|",
    ]
    lines.extend(f"| {area} | {count} |" for area, count in summary["files_by_area"].items())
    lines += ["", "## Status counts", "", "| Status | Files |", "|---|---:|"]
    lines.extend(f"| {status} | {count} |" for status, count in summary["status_counts"].items())
    lines += ["", "## Exact duplicate files", ""]
    if summary["exact_duplicates"]:
        for group in summary["exact_duplicates"]:
            lines.append(f"- SHA-256 `{group['sha256']}` ({group['size_bytes']} bytes):")
            lines.extend(f"  - `{path}`" for path in group["paths"])
    else:
        lines.append("No exact duplicate files found.")
    lines += [
        "",
        "The CSV contains one row per tracked data file. LFS hashes are compared with the "
        "pointer in the audited Git commit. Local hashes are calculated from hydrated bytes.",
        "Pointer stubs are reported as not hydrated, never as verified.",
        "",
    ]
    (output_dir / "data_inventory_report.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output-dir", type=Path, default=Path("reports/data_audit"))
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    output_dir = args.output_dir if args.output_dir.is_absolute() else root / args.output_dir
    try:
        rows, summary = inventory(root)
        write_outputs(output_dir, rows, summary)
    except (OSError, RuntimeError, UnicodeError) as exc:
        print(f"Data inventory audit failed: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(summary, indent=2))
    return 1 if args.strict and not summary["strict_pass"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
