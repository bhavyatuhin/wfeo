
from pathlib import Path
import json
from datetime import datetime, timezone

import geopandas as gpd
import numpy as np
import rasterio
import pyflwdir

from affine import Affine
from rasterio.enums import Resampling
from rasterio.features import geometry_mask, rasterize
from rasterio.warp import reproject


# Resolve paths from this script, not from the terminal's working directory.
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

STUDY_ID = "bhayli"
TARGET_CRS = "EPSG:32643"

SOURCE_DEM = (
    DATA / "raw" / "elevation" / "copernicus"
    / "bhayli_dem_30m.tif"
)
BOUNDARY_FILE = DATA / "boundaries" / "bhayli_study_area.geojson"
ROADS_FILE = (
    DATA / "processed" / "bhayli" / "transport_network"
    / "bhayli_roads.geojson"
)

OUTPUT_DIR = (
    DATA / "processed" / "bhayli" / "engineering"
    / "drainage_catchment_15km"
)

BUFFER_M = 15000
CELL_SIZE = 30
NODATA = -9999.0
FLOW_NODATA = 247
STREAM_THRESHOLDS_HA = [10, 25, 50, 100]


def write_raster(path, array, transform, crs, nodata, dtype):
    profile = {
        "driver": "GTiff",
        "height": array.shape[0],
        "width": array.shape[1],
        "count": 1,
        "dtype": dtype,
        "crs": crs,
        "transform": transform,
        "nodata": nodata,
        "compress": "deflate",
        "predictor": 3 if dtype.startswith("float") else 2,
        "tiled": True,
    }

    with rasterio.open(path, "w", **profile) as dst:
        dst.write(array.astype(dtype), 1)


def main():
    print("=" * 70)
    print("B H A Y L I   E N G I N E E R I N G   C A T C H M E N T   M O D E L")
    print("=" * 70)

    # Preserve every previous result.
    if OUTPUT_DIR.exists():
        raise FileExistsError(
            f"Output folder already exists. Nothing was overwritten:\n{OUTPUT_DIR}"
        )

    for path in [SOURCE_DEM, BOUNDARY_FILE, ROADS_FILE]:
        if not path.exists():
            raise FileNotFoundError(f"Required input is missing: {path}")

    OUTPUT_DIR.mkdir(parents=True)

    boundary = gpd.read_file(BOUNDARY_FILE)
    if boundary.empty:
        raise ValueError("Study boundary is empty.")
    if boundary.crs is None:
        raise ValueError("Study boundary has no CRS.")

    boundary = boundary.to_crs(TARGET_CRS)
    study_polygon = boundary.geometry.union_all()

    # Expand the study polygon before creating the processing grid.
    buffered_polygon = study_polygon.buffer(BUFFER_M)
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
    print("Cell size:", CELL_SIZE, "m")
    print("Buffer around study boundary:", BUFFER_M, "m")
    print("Grid:", width, "x", height)
    print("Total grid cells:", width * height)

    # Reproject the existing Copernicus DEM.
    dem = np.full((height, width), NODATA, dtype=np.float32)

    with rasterio.open(SOURCE_DEM) as src:
        if src.crs is None:
            raise ValueError("Source DEM has no CRS.")

        print("Source DEM CRS:", src.crs)
        print("Source DEM resolution:", src.res)

        reproject(
            source=rasterio.band(src, 1),
            destination=dem,
            src_transform=src.transform,
            src_crs=src.crs,
            src_nodata=src.nodata,
            dst_transform=transform,
            dst_crs=TARGET_CRS,
            dst_nodata=NODATA,
            resampling=Resampling.bilinear,
            init_dest_nodata=True,
        )

    valid = np.isfinite(dem) & (dem != NODATA)
    valid_count = int(valid.sum())

    if valid_count == 0:
        raise ValueError("No valid DEM cells after reprojection.")

    coverage = valid_count / (height * width)
    print("Valid DEM cells:", valid_count)
    print("Grid DEM coverage:", round(coverage * 100, 2), "%")

    if coverage < 0.95:
        raise ValueError(
            "Less than 95% of the processing grid has valid DEM data. "
            "Inspect source coverage before continuing."
        )

    write_raster(
        OUTPUT_DIR / "dem_utm_30m.tif",
        dem,
        transform,
        TARGET_CRS,
        NODATA,
        "float32",
    )

    # Depression conditioning.
    print("\nCONDITIONING TERRAIN")
    conditioned, d8 = pyflwdir.dem.fill_depressions(
        dem,
        nodata=NODATA,
        max_depth=-1.0,
        outlets="edge",
        connectivity=8,
    )

    fill_depth = np.full(dem.shape, NODATA, dtype=np.float32)
    fill_depth[valid] = np.maximum(
        conditioned[valid] - dem[valid],
        0.0,
    )

    write_raster(
        OUTPUT_DIR / "dem_conditioned_30m.tif",
        conditioned,
        transform,
        TARGET_CRS,
        NODATA,
        "float32",
    )

    write_raster(
        OUTPUT_DIR / "fill_depth_m.tif",
        fill_depth,
        transform,
        TARGET_CRS,
        NODATA,
        "float32",
    )

    # D8 flow network and upstream area.
    print("\nDERIVING FLOW DIRECTIONS AND CONTRIBUTING AREA")
    flow = pyflwdir.from_array(
        d8,
        ftype="d8",
        transform=transform,
        latlon=False,
    )

    accumulation = flow.upstream_area(unit="ha")

    write_raster(
        OUTPUT_DIR / "flow_direction_d8.tif",
        d8,
        transform,
        TARGET_CRS,
        FLOW_NODATA,
        "uint8",
    )

    write_raster(
        OUTPUT_DIR / "flow_accumulation_ha.tif",
        accumulation,
        transform,
        TARGET_CRS,
        NODATA,
        "float32",
    )

    # Identify cells inside the actual study boundary.
    inside = geometry_mask(
        [study_polygon.__geo_interface__],
        out_shape=dem.shape,
        transform=transform,
        invert=True,
    )

    study_valid = inside & valid
    accumulation_valid = (
        study_valid
        & np.isfinite(accumulation)
        & (accumulation != NODATA)
    )

    if not accumulation_valid.any():
        raise ValueError("No valid accumulation cells inside study area.")

    # Read and project mapped roads.
    roads = gpd.read_file(ROADS_FILE)

    if roads.empty:
        raise ValueError("Road network is empty.")
    if roads.crs is None:
        raise ValueError("Road network has no CRS.")

    roads = roads.to_crs(TARGET_CRS)
    roads = roads[
        roads.geometry.notna()
        & ~roads.geometry.is_empty
    ].copy()

    print("\nROAD NETWORK")
    print("Mapped road features:", len(roads))

    # Rasterize mapped road geometry onto the DEM grid.
    road_shapes = [
        (geom, 1)
        for geom in roads.geometry
        if geom is not None and not geom.is_empty
    ]

    road_mask = rasterize(
        road_shapes,
        out_shape=dem.shape,
        transform=transform,
        fill=0,
        all_touched=True,
        dtype="uint8",
    ).astype(bool)

    # Candidate flow cells that also touch mapped roads.
    candidate_records = []

    print("\nCANDIDATE FLOW / ROAD INTERSECTIONS")

    for threshold in STREAM_THRESHOLDS_HA:
        flow_cells = (
            accumulation_valid
            & (accumulation >= threshold)
        )

        crossing_cells = flow_cells & road_mask & inside

        rows, cols = np.where(crossing_cells)
        count = len(rows)

        print(
            f"Contributing area >= {threshold} ha: "
            f"{count} candidate road-intersection cells"
        )

        for row, col in zip(rows, cols):
            x, y = rasterio.transform.xy(
                transform, int(row), int(col), offset="center"
            )

            candidate_records.append({
                "threshold_ha": threshold,
                "accumulation_ha": float(accumulation[row, col]),
                "row": int(row),
                "col": int(col),
                "geometry": __import__("shapely.geometry", fromlist=["Point"]).Point(x, y),
            })

    if candidate_records:
        candidates = gpd.GeoDataFrame(
            candidate_records,
            geometry="geometry",
            crs=TARGET_CRS,
        )

        candidates.to_crs("EPSG:4326").to_file(
            OUTPUT_DIR / "candidate_road_flow_intersection_cells.geojson",
            driver="GeoJSON",
        )
    else:
        candidates = gpd.GeoDataFrame(
            {
                "threshold_ha": [],
                "accumulation_ha": [],
                "row": [],
                "col": [],
            },
            geometry=gpd.GeoSeries([], crs=TARGET_CRS),
            crs=TARGET_CRS,
        )

        candidates.to_file(
            OUTPUT_DIR / "candidate_road_flow_intersection_cells.geojson",
            driver="GeoJSON",
        )

    # Summarize contributing areas within the study boundary.
    study_areas = accumulation[accumulation_valid]
    study_fills = fill_depth[study_valid & (fill_depth != NODATA)]

    threshold_counts = {
        str(threshold): int(
            np.sum(study_areas >= threshold)
        )
        for threshold in STREAM_THRESHOLDS_HA
    }

    crossing_counts = {
        str(threshold): int(
            np.sum(
                accumulation_valid
                & road_mask
                & (accumulation >= threshold)
            )
        )
        for threshold in STREAM_THRESHOLDS_HA
    }

    # How many high-accumulation cells lie on the study boundary?
    boundary_edge = boundary.geometry.boundary.union_all()
    boundary_band = boundary_edge.buffer(CELL_SIZE * 1.5)

    boundary_cells = geometry_mask(
        [boundary_band.__geo_interface__],
        out_shape=dem.shape,
        transform=transform,
        invert=True,
    )

    boundary_accumulation = accumulation[
        boundary_cells
        & valid
        & np.isfinite(accumulation)
        & (accumulation != NODATA)
    ]

    summary = {
        "study_id": STUDY_ID,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source_dem": str(SOURCE_DEM.relative_to(ROOT)),
        "roads_source": str(ROADS_FILE.relative_to(ROOT)),
        "target_crs": TARGET_CRS,
        "resolution_m": CELL_SIZE,
        "processing_buffer_m": BUFFER_M,
        "processing_extent": (
            "Rectangular UTM grid covering the study boundary "
            "expanded by a 15 km buffer"
        ),
        "grid": {
            "width": width,
            "height": height,
            "total_cells": int(width * height),
            "valid_dem_cells": valid_count,
            "valid_dem_coverage_percent": round(coverage * 100, 3),
        },
        "terrain_method": {
            "flow_algorithm": "D8",
            "software": "PyFlwDir",
            "depression_conditioning": "fill to pour point",
            "max_depth": -1.0,
            "outlets": "edge",
            "connectivity": 8,
        },
        "study_area": {
            "valid_dem_cells": int(study_valid.sum()),
            "maximum_contributing_area_ha": float(np.max(study_areas)),
            "median_contributing_area_ha": float(np.median(study_areas)),
            "mean_fill_depth_m": float(np.mean(study_fills)),
            "maximum_fill_depth_m": float(np.max(study_fills)),
            "cells_by_contributing_area_threshold_ha": threshold_counts,
        },
        "study_boundary_edge": {
            "valid_cells_in_boundary_band": int(len(boundary_accumulation)),
            "maximum_contributing_area_ha": (
                float(np.max(boundary_accumulation))
                if len(boundary_accumulation) else None
            ),
            "cells_at_or_above_10ha": int(
                np.sum(boundary_accumulation >= 10)
            ),
            "cells_at_or_above_100ha": int(
                np.sum(boundary_accumulation >= 100)
            ),
        },
        "road_intersections": {
            "mapped_road_features": int(len(roads)),
            "candidate_intersection_cells_by_threshold_ha": crossing_counts,
            "interpretation": (
                "Raster cells where mapped roads overlap terrain-derived "
                "flow accumulation thresholds. These are screening cells, "
                "not confirmed culvert locations, hydraulic bottlenecks, "
                "or observed flood points."
            ),
        },
        "thresholds_ha": STREAM_THRESHOLDS_HA,
        "limitations": [
            "The DEM is 30 m and cannot resolve roadside drains or small culverts.",
            "The 15 km processing extent does not guarantee complete upstream catchments.",
            "Flow accumulation is terrain-derived and is not observed flood discharge.",
            "The D8 method assigns one downslope direction per cell.",
            "All depressions are filled to pour points in this scenario.",
            "Roads are rasterized for screening; actual road embankments and culverts are not modelled.",
            "Buildings, drains, rainfall, infiltration, groundwater and water levels are not represented.",
            "Candidate road-intersection cells require field verification.",
        ],
        "outputs": {
            "dem": "dem_utm_30m.tif",
            "conditioned_dem": "dem_conditioned_30m.tif",
            "fill_depth": "fill_depth_m.tif",
            "flow_direction": "flow_direction_d8.tif",
            "flow_accumulation": "flow_accumulation_ha.tif",
            "candidate_intersections": "candidate_road_flow_intersection_cells.geojson",
        },
    }

    summary_path = OUTPUT_DIR / "engineering_catchment_summary.json"
    summary_path.write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8",
    )

    print("\n" + "=" * 70)
    print("ENGINEERING CATCHMENT MODEL COMPLETED")
    print("=" * 70)
    print("Output folder:", OUTPUT_DIR)
    print("Maximum study-area contributing area:",
          round(float(np.max(study_areas)), 2), "ha")
    print("Boundary-band maximum contributing area:",
          round(float(np.max(boundary_accumulation)), 2)
          if len(boundary_accumulation) else "No valid cells", "ha")
    print("Candidate intersection cells:", len(candidates))
    print("Summary:", summary_path)


if __name__ == "__main__":
    main()
