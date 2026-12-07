#!/usr/bin/env python3
"""
Bhayli land-cover extraction using ESA WorldCover 2021 v200 (10 m).

Run from the WFEO project root:
    uv run python .\scripts\analyze_bhayli_worldcover.py

Creates:
    data/raw/land_cover/esa_worldcover_2021/
    data/processed/bhayli/engineering/land_cover_worldcover_2021_v1/
        land_cover_summary.csv
        land_cover_summary.json
        land_cover_methodology.md
        bhayli_land_cover_clip.tif

Requires rasterio, numpy, pyproj, shapely, requests.
"""
from __future__ import annotations

import json
import math
import hashlib
from pathlib import Path
from datetime import datetime, timezone

import numpy as np
import rasterio
from rasterio.mask import mask
from pyproj import Transformer
from shapely.geometry import Point, mapping
from shapely.ops import transform

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "land_cover" / "esa_worldcover_2021"
OUT = ROOT / "data" / "processed" / "bhayli" / "engineering" / "land_cover_worldcover_2021_v1"
TILE = "N21E072"
URL = (
    "https://esa-worldcover.s3.eu-central-1.amazonaws.com/"
    f"v200/2021/map/ESA_WorldCover_10m_2021_v200_{TILE}_Map.tif"
)
RASTER = RAW / f"ESA_WorldCover_10m_2021_v200_{TILE}_Map.tif"

CENTER_LON, CENTER_LAT = 73.12697, 22.29052
RADIUS_M = 2111.004
AREA_KM2_TARGET = 14.0

CLASSES = {
    10: "Tree cover",
    20: "Shrubland",
    30: "Grassland",
    40: "Cropland",
    50: "Built-up",
    60: "Bare / sparse vegetation",
    70: "Snow and ice",
    80: "Permanent water bodies",
    90: "Herbaceous wetland",
    95: "Mangroves",
    100: "Moss and lichen",
}

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()

def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)

    if not RASTER.exists():
        print("Downloading ESA WorldCover 2021 tile (this is a large GeoTIFF)...")
        try:
            import requests
        except ImportError as exc:
            raise SystemExit("Missing requests. Install with: uv add requests") from exc
        tmp = RASTER.with_suffix(".tif.part")
        with requests.get(URL, stream=True, timeout=(30, 180)) as response:
            response.raise_for_status()
            with tmp.open("wb") as f:
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        f.write(chunk)
        tmp.replace(RASTER)

    # The submitted boundary metadata defines a 2,111.004 m projected circle.
    # Reconstruct the exact intended circle from its centre/radius, rather than
    # approximating the long coordinate ring pasted into chat.
    to_utm = Transformer.from_crs("EPSG:4326", "EPSG:32643", always_xy=True)
    to_wgs = Transformer.from_crs("EPSG:32643", "EPSG:4326", always_xy=True)
    cx, cy = to_utm.transform(CENTER_LON, CENTER_LAT)
    circle_utm = Point(cx, cy).buffer(RADIUS_M, resolution=256)
    circle_wgs = transform(to_wgs.transform, circle_utm)
    expected_area = math.pi * RADIUS_M * RADIUS_M / 1_000_000

    with rasterio.open(RASTER) as src:
        if src.crs is None:
            raise SystemExit("WorldCover raster has no CRS.")
        geom_src = transform(
            Transformer.from_crs("EPSG:4326", src.crs, always_xy=True).transform,
            circle_wgs,
        )
        clipped, clipped_transform = mask(src, [mapping(geom_src)], crop=True, filled=False)
        band = clipped[0]
        valid = ~np.ma.getmaskarray(band)
        values = np.asarray(band.data)[valid]
        if values.size == 0:
            raise SystemExit("No valid WorldCover pixels intersect the Bhayli boundary.")

        unique, counts = np.unique(values, return_counts=True)
        total = int(counts.sum())
        rows = []
        for code, count in zip(unique.tolist(), counts.tolist()):
            code = int(code)
            count = int(count)
            area_m2 = count * 100.0  # nominal 10 m x 10 m pixel area
            rows.append({
                "class_code": code,
                "land_cover_class": CLASSES.get(code, f"Unclassified ({code})"),
                "pixel_count": count,
                "area_ha": round(area_m2 / 10_000, 4),
                "area_km2": round(area_m2 / 1_000_000, 6),
                "percent_of_valid_pixels": round(100 * count / total, 4),
            })

        # Write a masked clip for reproducibility and visual inspection.
        profile = src.profile.copy()
        profile.update(
            height=clipped.shape[1],
            width=clipped.shape[2],
            transform=clipped_transform,
            compress="deflate",
            nodata=0,
        )
        clip_path = OUT / "bhayli_land_cover_clip.tif"
        out_arr = np.where(np.ma.getmaskarray(clipped), 0, clipped.data).astype("uint8")
        with rasterio.open(clip_path, "w", **profile) as dst:
            dst.write(out_arr, 1)

    rows.sort(key=lambda r: r["pixel_count"], reverse=True)
    import csv
    csv_path = OUT / "land_cover_summary.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    built = next((r["percent_of_valid_pixels"] for r in rows if r["class_code"] == 50), 0.0)
    vegetation_codes = {10, 20, 30, 40, 90, 95, 100}
    vegetation_pct = sum(r["percent_of_valid_pixels"] for r in rows if r["class_code"] in vegetation_codes)
    water_pct = sum(r["percent_of_valid_pixels"] for r in rows if r["class_code"] == 80)
    bare_pct = sum(r["percent_of_valid_pixels"] for r in rows if r["class_code"] == 60)

    metadata = {
        "dataset": "ESA WorldCover 10 m 2021 v200",
        "dataset_doi": "10.5281/zenodo.7254221",
        "source_url": URL,
        "tile": TILE,
        "source_raster_sha256": sha256(RASTER),
        "analysis_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "study_area": "Bhayli, Vadodara, India",
        "boundary_source": "User-provided bhayli_study_area GeoJSON metadata",
        "boundary_method": "Reconstructed projected circle from supplied centre and radius metadata",
        "boundary_status": "candidate_pending_validation_and_visual_review",
        "center_lon": CENTER_LON,
        "center_lat": CENTER_LAT,
        "radius_m": RADIUS_M,
        "nominal_area_km2": AREA_KM2_TARGET,
        "calculated_circle_area_km2": round(expected_area, 6),
        "valid_pixel_count": total,
        "nominal_pixel_area_m2": 100,
        "built_up_percent": built,
        "vegetation_and_cropland_percent": round(vegetation_pct, 4),
        "water_percent": round(water_pct, 4),
        "bare_sparse_percent": round(bare_pct, 4),
        "classes": rows,
        "limitations": [
            "WorldCover represents 2021 conditions, not current 2026 land cover.",
            "10 m classification is not a direct measurement of impervious fraction within mixed pixels.",
            "Built-up class is not identical to hydraulically impervious area.",
            "The project boundary is a candidate circular study area, not a surveyed municipal or catchment boundary.",
            "Land-cover percentages alone do not determine runoff coefficients; surface condition, soil, slope, drainage connectivity and antecedent wetness also matter.",
            "Use the output for preliminary screening and coefficient-range development, not construction design."
        ],
    }
    (OUT / "land_cover_summary.json").write_text(
        json.dumps(metadata, indent=2), encoding="utf-8"
    )

    methodology = f"""# Bhayli land-cover assessment — ESA WorldCover 2021

## Result
- Valid classified pixels: {total:,}
- Nominal area represented by valid pixels: {total * 100 / 1_000_000:.4f} km²
- Built-up class (code 50): {built:.2f}%
- Vegetation/cropland/wetland aggregate: {vegetation_pct:.2f}%
- Permanent water: {water_pct:.2f}%
- Bare/sparse vegetation: {bare_pct:.2f}%

## Method
The user-provided Bhayli study-area GeoJSON identifies a projected circular candidate boundary centred at
{CENTER_LAT:.5f}° N, {CENTER_LON:.5f}° E with radius {RADIUS_M:.3f} m. The analysis reconstructs
that circle in EPSG:32643, transforms it to the ESA WorldCover raster CRS, masks the 2021 v200
10 m classification, and counts valid pixels by class. Each nominal 10 m pixel is reported as 100 m².

## Source
Zanaga et al. (2022), ESA WorldCover 10 m 2021 v200, DOI: 10.5281/zenodo.7254221.
Tile: {TILE}. Source file SHA-256: {sha256(RASTER)}.

## Interpretation and limitations
WorldCover is a remotely sensed categorical land-cover product for 2021. Built-up is a land-cover
class, not a measured impervious-surface fraction. It must not be equated directly with paved area
or a runoff coefficient. The project boundary is explicitly marked pending validation. Percentages
are preliminary screening evidence and do not establish drainage connectivity, soil infiltration,
runoff coefficients, flood extent, or design discharge. Field verification and current imagery review
remain necessary before final design.
"""
    (OUT / "land_cover_methodology.md").write_text(methodology, encoding="utf-8")

    print(f"Completed. Output folder: {OUT}")
    print(f"Valid pixels: {total:,}")
    for row in rows:
        print(f"{row['class_code']:>3} {row['land_cover_class']:<28} "
              f"{row['area_ha']:>9.2f} ha  {row['percent_of_valid_pixels']:>7.2f}%")

if __name__ == "__main__":
    main()
