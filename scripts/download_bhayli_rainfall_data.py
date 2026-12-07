#!/usr/bin/env python3
"""Download the official Gujarat SW-GW hourly rainfall CSVs (National Water Data Portal).

Dataset : Rainfall (Telemetry - Hourly), Gujarat Surface Water Groundwater Department
Page    : https://nwdp.nwic.gov.in/dataset/rainfall-telemetry-hourly-gujarat-surface-water-groundwater-department
Periods : 1991-2020 and 2021-2025

Behaviour
  * Saves each CSV exactly as served, under its original file name, in
    <project root>/data/raw/rainfall/gujarat_sw_gw/
  * Never overwrites: a file that already exists is skipped and left untouched.
  * Downloads to "<name>.part" and moves the file into place only once it is
    complete, so an interrupted run cannot leave a truncated CSV behind.
  * Records each download in manifest.json (same folder): file name, source URL,
    download date (UTC), size and SHA-256. The manifest is append-only - existing
    entries are never edited (a re-download simply adds a newer entry).

Usage (from any directory):
    python scripts/download_bhayli_rainfall_data.py

Standard library only; Python 3.8+. Exit status is 1 if any download failed.
"""
from __future__ import annotations

import hashlib
import http.client
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #
PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_ROOT / "data" / "raw" / "rainfall" / "gujarat_sw_gw"
MANIFEST_PATH = OUTPUT_DIR / "manifest.json"

SOURCE = "National Water Data Portal (National Water Informatics Centre, Ministry of Jal Shakti)"
DATASET = "Rainfall (Telemetry - Hourly), Gujarat Surface Water Groundwater Department"
DATASET_PAGE = (
    "https://nwdp.nwic.gov.in/dataset/"
    "rainfall-telemetry-hourly-gujarat-surface-water-groundwater-department"
)

# Direct CSV links, copied from the dataset page above.
# The saved file name is the last segment of each URL (i.e. the portal's own name).
DOWNLOADS = [
    {
        "period": "1991-2020",
        "url": "https://nwdp.nwic.gov.in/dataset/0e4287ff-d314-40e8-960c-f9ae977deed3/resource/e6b1675d-05b1-45f9-a4da-0769d1094210/download/rainfall_tel_hr_gujarat-sw-gw_gj_1991_2020.csv",  # noqa: E501
    },
    {
        "period": "2021-2025",
        "url": "https://nwdp.nwic.gov.in/dataset/0e4287ff-d314-40e8-960c-f9ae977deed3/resource/8d2634f5-3f85-4e6e-9a33-c98becb98b12/download/rainfall_tel_hr_gujarat_sw_gw_gj_2021_2025.csv",  # noqa: E501
    },
]

USER_AGENT = "Mozilla/5.0 (compatible; bhayli-rainfall-downloader/1.0)"
TIMEOUT_SECONDS = 60  # per network operation, not for the whole download
CHUNK_BYTES = 1024 * 1024
PROGRESS_EVERY_BYTES = 50 * 1024 * 1024
MAX_ATTEMPTS = 3
RETRY_DELAY_SECONDS = 5  # multiplied by the attempt number


# --------------------------------------------------------------------------- #
# Downloading
# --------------------------------------------------------------------------- #
class DownloadError(Exception):
    """A failed attempt; `retryable` says whether trying again makes sense."""

    def __init__(self, message: str, retryable: bool = True) -> None:
        super().__init__(message)
        self.retryable = retryable


def _remove(path: Path) -> None:
    try:
        path.unlink()
    except FileNotFoundError:
        pass


def _fetch(url: str, part: Path) -> tuple[int, str]:
    """Stream `url` into `part`. Returns (size in bytes, SHA-256 hex digest)."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        response = urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS)
    except urllib.error.HTTPError as exc:
        retryable = exc.code >= 500 or exc.code in (408, 429)
        raise DownloadError(f"HTTP {exc.code} {exc.reason}", retryable) from exc
    except (OSError, http.client.HTTPException) as exc:  # includes URLError and timeouts
        raise DownloadError(f"connection failed: {exc}") from exc

    with response:
        content_type = response.headers.get("Content-Type", "")
        if "html" in content_type.lower():
            raise DownloadError(f"received an HTML page ({content_type}), not a CSV")
        length = response.headers.get("Content-Length", "")
        expected = int(length) if length.isdigit() else None

        digest = hashlib.sha256()
        size = 0
        with open(part, "wb") as out:
            while True:
                try:
                    chunk = response.read(CHUNK_BYTES)
                except (OSError, http.client.HTTPException) as exc:
                    raise DownloadError(f"connection lost mid-download: {exc}") from exc
                if not chunk:
                    break
                if size == 0 and chunk.lstrip()[:1] == b"<":
                    raise DownloadError("received an HTML page, not a CSV")
                out.write(chunk)
                digest.update(chunk)
                before, size = size, size + len(chunk)
                if before // PROGRESS_EVERY_BYTES != size // PROGRESS_EVERY_BYTES:
                    of = f" of {expected / 2**20:,.0f}" if expected else ""
                    print(f"    {size / 2**20:,.0f}{of} MiB ...", flush=True)

    if size == 0:
        raise DownloadError("received an empty file")
    if expected is not None and size != expected:
        raise DownloadError(f"incomplete download: {size:,} of {expected:,} bytes")
    return size, digest.hexdigest()


def _publish(part: Path, dest: Path) -> None:
    """Put a finished download in place. Never replaces an existing `dest`."""
    try:
        os.link(part, dest)  # atomic; raises FileExistsError if `dest` exists
    except FileExistsError:
        raise
    except (OSError, NotImplementedError):
        # Filesystem without hard links: fall back to check-then-rename.
        if dest.exists():
            raise FileExistsError(str(dest)) from None
        part.rename(dest)


def download(url: str, dest: Path) -> tuple[int, str]:
    """Download `url` to `dest` (which must not exist yet). Returns (size, sha256).

    Raises DownloadError on failure, FileExistsError if `dest` appears meanwhile.
    """
    part = dest.with_name(dest.name + ".part")
    try:
        attempt = 1
        while True:
            try:
                size, sha256 = _fetch(url, part)
                break
            except DownloadError as exc:
                if not exc.retryable or attempt >= MAX_ATTEMPTS:
                    raise
                wait = RETRY_DELAY_SECONDS * attempt
                print(f"    attempt {attempt} failed ({exc}); retrying in {wait} s ...", flush=True)
                time.sleep(wait)
                attempt += 1
        _publish(part, dest)
    finally:
        _remove(part)  # no-op if the .part file was already moved into place
    return size, sha256


# --------------------------------------------------------------------------- #
# Manifest
# --------------------------------------------------------------------------- #
def load_manifest() -> dict:
    """Load the existing manifest, or return an empty one (nothing is written yet)."""
    if not MANIFEST_PATH.exists():
        return {"source": SOURCE, "dataset": DATASET, "dataset_page": DATASET_PAGE, "files": []}
    try:
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), list):
            raise ValueError("expected a JSON object with a 'files' list")
    except (OSError, ValueError) as exc:
        sys.exit(
            f"ERROR: cannot use the existing manifest {MANIFEST_PATH}: {exc}\n"
            "Fix it or move it aside, then run again. Nothing was downloaded."
        )
    return manifest


def save_manifest(manifest: dict) -> None:
    tmp = MANIFEST_PATH.with_name(MANIFEST_PATH.name + ".tmp")
    tmp.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, MANIFEST_PATH)


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = load_manifest()  # fail early if an existing manifest is unreadable
    recorded = {e.get("filename") for e in manifest["files"] if isinstance(e, dict)}
    downloaded = skipped = failed = 0

    for item in DOWNLOADS:
        url = item["url"]
        dest = OUTPUT_DIR / Path(urlparse(url).path).name
        print(f"[{item['period']}] {dest.name}")

        if dest.exists():
            note = "" if dest.name in recorded else " (not listed in manifest.json)"
            print(f"    already exists - skipped, left untouched{note}")
            skipped += 1
            continue

        print(f"    downloading {url}", flush=True)
        try:
            size, sha256 = download(url, dest)
        except FileExistsError:
            print("    file appeared during the download - skipped, left untouched")
            skipped += 1
            continue
        except (DownloadError, OSError) as exc:
            print(f"    FAILED: {exc}")
            failed += 1
            continue

        manifest["files"].append(
            {
                "filename": dest.name,
                "period": item["period"],
                "source_url": url,
                "download_date": datetime.now(timezone.utc).date().isoformat(),
                "size_bytes": size,
                "sha256": sha256,
            }
        )
        save_manifest(manifest)
        print(f"    saved {size / 2**20:,.1f} MiB (sha256 {sha256[:12]}...)")
        downloaded += 1

    print(f"Done: {downloaded} downloaded, {skipped} skipped, {failed} failed. Folder: {OUTPUT_DIR}")
    return 1 if failed else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit("\nInterrupted - partial downloads removed.")
