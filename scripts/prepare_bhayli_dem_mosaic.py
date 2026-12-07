
from pathlib import Path
import hashlib
import json
from datetime import datetime, timezone

import geopandas as gpd
import numpy as np
import rasterio

from affine import Affine
from rasterio.enums import Resampling
from rasterio.features import geometry_mask, shapes
from rasterio.warp import reproject
from shapely.geometry import shape


# ------------------------------------------------------------
# PROJECT CONFIGURATION
# ------------------------------------------------------------

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

STUDY_ID = "bhayli"
TARGET_CRS = "EPSG:32643"

BOUNDARY_FILE = DATA / "boundaries" / "bhayli_study_area.geojson"

SOURCE_DEMS = [
    DATA / "raw" / "elevation" / "copernicus"
    / "bhayli_dem_30m.tif",

    DATA / "raw" / "elevation" / "copernicus"
    / "Copernicus_DSM_COG_10_N22_00_E072_00_DEM.tif",
]

OUTPUT_DIR = (
    DATA / "processed" / "bhayli" / "engineering"
    / "dem_mosaic_15km_v1"
)

BUFFER_M = 15000
CELL_SIZE = 30
NODATA = -9999.0


# ------------------------------------------------------------
# HELPERS
# ------------------------------------------------------------

def sha256_file(path):
    digest = hashlib.sha256()

    with open(path, "rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)

    return digest.hexdigest()


def save_raster(path, array, transform, crs, nodata):
    profile = {
        "driver": "GTiff",
        "height": array.shape[0],
        "width": array.shape[1],
        "count": 1,
        "dtype": array.dtype,
        "crs": crs,
        "transform": transform,
        "nodata": nodata,
        "compress": "deflate",
        "predictor": 3 if array.dtype.kind == "f" else 2,
        "tiled": True,
    }

    with rasterio.open(path, "w", **profile) as dst:
        dst.write(array, 1)


# ------------------------------------------------------------
# MAIN
# ------------------------------------------------------------

def main():

    print("=" * 72)
    print("B H A Y L I   D E M   M O S A I C   P R E P A R A T I O N")
    print("=" * 72)

    if OUTPUT_DIR.exists():
        raise FileExistsError(
            "Output directory already exists. Nothing overwritten:\n"
            f"{OUTPUT_DIR}"
        )

    for path in [BOUNDARY_FILE, *SOURCE_DEMS]:
        if not path.exists():
            raise FileNotFoundError(f"Missing input: {path}")

    # Read and project the actual study boundary.
    boundary = gpd.read_file(BOUNDARY_FILE)

    if boundary.empty or boundary.crs is None:
        raise ValueError("Study boundary is empty or has no CRS.")

    boundary = boundary.to_crs(TARGET_CRS)
    study_polygon = boundary.geometry.union_all()

    if study_polygon.is_empty:
        raise ValueError("Study polygon is empty.")

    buffered_polygon = study_polygon.buffer(BUFFER_M)

    # Reproduce the grid construction in the existing
    # catchment-processing script.
    xmin, ymin, xmax, ymax = buffered_polygon.bounds

    xmin = np.floor(xmin / CELL_SIZE) * CELL_SIZE
    ymin = np.floor(ymin / CELL_SIZE) * CELL_SIZE
    xmax = np.ceil(xmax / CELL_SIZE) * CELL_SIZE
    ymax = np.ceil(ymax / CELL_SIZE) * CELL_SIZE

    width = int(round((xmax - xmin) / CELL_SIZE))
    height = int(round((ymax - ymin) / CELL_SIZE))

    transform = Affine(
        CELL_SIZE, 0, xmin,
        0, -CELL_SIZE, ymax,
    )

    print("\nPROCESSING GRID")
    print("CRS:", TARGET_CRS)
    print("Resolution:", CELL_SIZE, "metres")
    print("Buffer:", BUFFER_M, "metres")
    print("Dimensions:", width, "x", height)

    # Create destination arrays.
    mosaic = np.full(
        (height, width),
        NODATA,
        dtype=np.float32,
    )

    valid = np.zeros(
        (height, width),
        dtype=np.uint8,
    )

    source_records = []
    overlap_cells = 0

    # --------------------------------------------------------
    # REPROJECT EACH SOURCE TILE
    # --------------------------------------------------------

    for source_path in SOURCE_DEMS:

        print("\nSOURCE:", source_path.name)

        with rasterio.open(source_path) as src:

            if src.crs is None:
                raise ValueError(
                    f"Source has no CRS: {source_path.name}"
                )

            source_array = src.read(1).astype(np.float32)

            source_valid = (
                (src.dataset_mask() > 0)
                & np.isfinite(source_array)
            )

            if not np.any(source_valid):
                raise ValueError(
                    f"No valid elevation cells: {source_path.name}"
                )

            source_array[~source_valid] = NODATA

            print("  CRS:", src.crs)
            print("  Bounds:", src.bounds)
            print("  Resolution:", src.res)
            print("  Valid source cells:", int(source_valid.sum()))

            # Temporary arrays for this tile.
            tile_dem = np.full(
                (height, width),
                NODATA,
                dtype=np.float32,
            )

            tile_valid = np.zeros(
                (height, width),
                dtype=np.uint8,
            )

            # Elevation reprojection.
            reproject(
                source=source_array,
                destination=tile_dem,
                src_transform=src.transform,
                src_crs=src.crs,
                src_nodata=NODATA,
                dst_transform=transform,
                dst_crs=TARGET_CRS,
                dst_nodata=NODATA,
                resampling=Resampling.bilinear,
                init_dest_nodata=True,
            )

            # Independent validity-mask reprojection.
            reproject(
                source=source_valid.astype(np.uint8),
                destination=tile_valid,
                src_transform=src.transform,
                src_crs=src.crs,
                dst_transform=transform,
                dst_crs=TARGET_CRS,
                dst_nodata=0,
                resampling=Resampling.nearest,
                init_dest_nodata=True,
            )

            tile_valid = (
                (tile_valid > 0)
                & np.isfinite(tile_dem)
                & (tile_dem != NODATA)
            )

            overlap = (valid > 0) & tile_valid
            overlap_cells += int(overlap.sum())

            # Only write cells actually covered by this tile.
            mosaic[tile_valid] = tile_dem[tile_valid]
            valid[tile_valid] = 1

            source_records.append({
                "filename": source_path.name,
                "sha256": sha256_file(source_path),
                "source_crs": str(src.crs),
                "bounds": [
                    float(src.bounds.left),
                    float(src.bounds.bottom),
                    float(src.bounds.right),
                    float(src.bounds.top),
                ],
                "dimensions": [src.width, src.height],
                "resolution": [
                    float(src.res[0]),
                    float(src.res[1]),
                ],
                "nodata": src.nodata,
                "valid_source_cells": int(source_valid.sum()),
            })

    # --------------------------------------------------------
    # CALCULATE COVERAGE INSIDE THE ACTUAL BUFFER POLYGON
    # --------------------------------------------------------

    inside_buffer = geometry_mask(
        [buffered_polygon.__geo_interface__],
        out_shape=(height, width),
        transform=transform,
        invert=True,
        all_touched=False,
    )

    total_buffer_cells = int(inside_buffer.sum())

    valid_buffer_cells = int(
        np.count_nonzero(inside_buffer & (valid > 0))
    )

    missing_buffer = inside_buffer & (valid == 0)

    missing_buffer_cells = int(missing_buffer.sum())

    if total_buffer_cells == 0:
        raise ValueError("No cells found inside the buffer.")

    coverage_pct = (
        valid_buffer_cells / total_buffer_cells
    ) * 100.0

    missing_pct = (
        missing_buffer_cells / total_buffer_cells
    ) * 100.0

    grid_coverage_pct = (
        np.count_nonzero(valid) / valid.size
    ) * 100.0

    print("\nCOVERAGE AUDIT")
    print("Total cells inside buffer:", total_buffer_cells)
    print("Valid cells inside buffer:", valid_buffer_cells)
    print("Missing cells inside buffer:", missing_buffer_cells)
    print("Buffer coverage:", round(coverage_pct, 3), "%")
    print("Missing buffer coverage:", round(missing_pct, 3), "%")
    print("Rectangular grid coverage:", round(grid_coverage_pct, 3), "%")
    print("Overlapping valid source cells:", overlap_cells)

    # --------------------------------------------------------
    # WRITE OUTPUTS
    # --------------------------------------------------------

    OUTPUT_DIR.mkdir(parents=True)

    dem_path = OUTPUT_DIR / "bhayli_dem_mosaic_30m_utm.tif"

    save_raster(
        dem_path,
        mosaic,
        transform,
        TARGET_CRS,
        NODATA,
    )

    # Save validity mask for independent auditing.
    mask_path = OUTPUT_DIR / "bhayli_dem_validity_mask.tif"

    save_raster(
        mask_path,
        valid.astype(np.uint8),
        transform,
        TARGET_CRS,
        0,
    )

    # Convert missing buffer areas to polygons.
    missing_features = []

    if missing_buffer_cells > 0:

        for geom, value in shapes(
            missing_buffer.astype(np.uint8),
            mask=missing_buffer,
            transform=transform,
        ):
            if value == 1:
                missing_features.append(shape(geom))

    if missing_features:

        missing_gdf = gpd.GeoDataFrame(
            {"gap_id": range(1, len(missing_features) + 1)},
            geometry=missing_features,
            crs=TARGET_CRS,
        )

        missing_gdf.to_file(
            OUTPUT_DIR / "missing_dem_coverage.geojson",
            driver="GeoJSON",
        )

    # Provenance and processing report.
    report = {
        "study_id": STUDY_ID,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "processing": {
            "method": "Independent reprojection of source DEM tiles onto one common UTM grid",
            "target_crs": TARGET_CRS,
            "target_cell_size_m": CELL_SIZE,
            "buffer_m": BUFFER_M,
            "elevation_resampling": "bilinear",
            "validity_mask_resampling": "nearest",
            "buffer_coverage_method": "Cell-centre inclusion in projected buffered study polygon",
            "synthetic_elevations_added": False,
            "depression_filling_performed": False,
            "flow_accumulation_performed": False,
        },
        "grid": {
            "width": width,
            "height": height,
            "bounds": [
                float(xmin),
                float(ymin),
                float(xmax),
                float(ymax),
            ],
            "transform": list(transform)[:6],
        },
        "coverage": {
            "buffer_total_cells": total_buffer_cells,
            "buffer_valid_cells": valid_buffer_cells,
            "buffer_missing_cells": missing_buffer_cells,
            "buffer_coverage_percent": coverage_pct,
            "buffer_missing_percent": missing_pct,
            "rectangular_grid_coverage_percent": grid_coverage_pct,
            "overlapping_valid_source_cells": overlap_cells,
        },
        "outputs": {
            "dem": dem_path.name,
            "validity_mask": mask_path.name,
            "missing_coverage_polygons": (
                "missing_dem_coverage.geojson"
                if missing_features else None
            ),
        },
        "sources": source_records,
        "limitations": [
            "Coverage measures DEM pixel availability, not elevation accuracy.",
            "Bilinear reprojection changes the source grid values.",
            "A complete DEM does not establish observed flood extent or discharge.",
            "The 30 m DEM cannot resolve roadside drains or small culverts.",
        ],
    }

    report_path = OUTPUT_DIR / "dem_mosaic_coverage_report.json"

    with open(report_path, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=2)

    print("\nOUTPUTS")
    print("DEM:", dem_path)
    print("Validity mask:", mask_path)
    print("Coverage report:", report_path)

    if missing_features:
        print(
            "Missing coverage polygons:",
            OUTPUT_DIR / "missing_dem_coverage.geojson",
        )

    print("\nFINAL STATUS")

    if missing_buffer_cells == 0:
        print("COMPLETE BUFFER COVERAGE")
    else:
        print("INCOMPLETE BUFFER COVERAGE")
        print("Do not run the catchment model yet.")

    print("\nNo original input files were modified.")
    print("=" * 72)


if __name__ == "__main__":
    main()
