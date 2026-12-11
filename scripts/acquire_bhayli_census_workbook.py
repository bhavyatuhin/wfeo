#!/usr/bin/env python3
"""Acquire the exact ORGI Census 2011 Bhayli PCA workbook with provenance checks."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
import urllib.request
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import BinaryIO
from urllib.parse import urlparse

SOURCE_URL = (
    "https://censusindia.mha.gov.in/nada/index.php/catalog/6677/download/9754/"
    "DDW_PCA2419_2011_MDDS%20with%20UI.xlsx"
)
ALLOWED_HOSTS = {"censusindia.mha.gov.in", "censusindia.gov.in"}
EXPECTED_FILENAME = "DDW_PCA2419_2011_MDDS with UI.xlsx"
MAX_BYTES = 100 * 1024 * 1024
CHUNK_SIZE = 1024 * 1024


class AcquisitionError(RuntimeError):
    """Raised when the official source cannot be safely archived."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _validate_xlsx(path: Path) -> None:
    if not zipfile.is_zipfile(path):
        raise AcquisitionError("Downloaded response is not an XLSX ZIP archive (possible HTML error page).")
    try:
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
            required = {"[Content_Types].xml", "xl/workbook.xml"}
            if not required.issubset(names):
                raise AcquisitionError("ZIP archive is missing required XLSX workbook components.")
            bad_member = archive.testzip()
            if bad_member:
                raise AcquisitionError(f"XLSX archive has a corrupt member: {bad_member}")
    except zipfile.BadZipFile as exc:
        raise AcquisitionError("Downloaded XLSX archive is corrupt.") from exc


def _stream_response(response: BinaryIO, destination: Path) -> int:
    total = 0
    with destination.open("xb") as output:
        while True:
            chunk = response.read(CHUNK_SIZE)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_BYTES:
                raise AcquisitionError(f"Download exceeds the {MAX_BYTES}-byte safety limit.")
            output.write(chunk)
    if total == 0:
        raise AcquisitionError("Official source returned an empty response.")
    return total


def acquire_workbook(
    destination: Path,
    *,
    opener=urllib.request.urlopen,
    source_url: str = SOURCE_URL,
) -> dict[str, object]:
    """Download once, validate, then atomically publish workbook and provenance."""
    if destination.exists():
        raise AcquisitionError(f"Refusing to overwrite existing file: {destination}")
    if destination.name != EXPECTED_FILENAME:
        raise AcquisitionError(f"Destination filename must be exactly {EXPECTED_FILENAME!r}.")
    if urlparse(source_url).scheme != "https" or urlparse(source_url).hostname not in ALLOWED_HOSTS:
        raise AcquisitionError("Source URL must use HTTPS on the official Census of India host.")

    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        request = urllib.request.Request(
            source_url,
            headers={"User-Agent": "WFEO-RACCESS-research/1.0", "Accept": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"},
        )
        with opener(request, timeout=60) as response:
            final_url = response.geturl()
            final_host = urlparse(final_url).hostname
            if urlparse(final_url).scheme != "https" or final_host not in ALLOWED_HOSTS:
                raise AcquisitionError(f"Refusing unexpected redirect destination: {final_url}")
            status = getattr(response, "status", 200)
            if status != 200:
                raise AcquisitionError(f"Official source returned HTTP {status}.")
            content_type = response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
            fd, temp_name = tempfile.mkstemp(prefix=".census-download-", suffix=".xlsx", dir=destination.parent)
            os.close(fd)
            temporary_path = Path(temp_name)
            temporary_path.unlink()
            byte_count = _stream_response(response, temporary_path)

        _validate_xlsx(temporary_path)
        digest = _sha256(temporary_path)
        if destination.exists():
            raise AcquisitionError(f"Refusing to overwrite existing file: {destination}")
        temporary_path.replace(destination)
        metadata: dict[str, object] = {
            "source": "Office of the Registrar General and Census Commissioner, India",
            "catalog_id": "6677",
            "resource_id": "9754",
            "source_url": source_url,
            "final_url": final_url,
            "retrieved_at_utc": datetime.now(UTC).isoformat(),
            "http_status": status,
            "content_type": content_type,
            "filename": destination.name,
            "bytes": byte_count,
            "sha256": digest,
            "validation": "xlsx_zip_integrity_passed",
            "administrative_record": "Bhayli (OG) Ward 26; PC11_PCA-TV-2419",
            "limitations": [
                "Download integrity does not verify the workbook's publisher beyond the official HTTPS endpoint.",
                "No population values are extracted by this acquisition step.",
                "Workbook row identity and ward-to-study-circle spatial equivalence require separate audits.",
            ],
        }
        sidecar = destination.with_suffix(destination.suffix + ".provenance.json")
        if sidecar.exists():
            destination.unlink()
            raise AcquisitionError(f"Refusing to overwrite existing provenance file: {sidecar}")
        sidecar.write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return metadata
    except Exception:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/raw/bhayli_census_2011") / EXPECTED_FILENAME,
        help="Destination for the original workbook (must not already exist).",
    )
    args = parser.parse_args()
    try:
        result = acquire_workbook(args.output)
    except (OSError, AcquisitionError, urllib.error.URLError) as exc:
        parser.exit(2, f"Acquisition failed: {exc}\n")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    import urllib.error

    main()
