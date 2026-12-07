
from pathlib import Path
import json
from datetime import datetime, timezone

import geopandas as gpd
import numpy as np
import rasterio
import pyflwdir

from affine import Affine
from rasterio.enums import Resampling
from rasterio.features import geometry_mask
from rasterio.warp import reproject


ROOT = Path("../data")
NODATA = -9999.0
FLOW_NODATA = 247
CELL_SIZE = 30
BUFFER_M = 5000

STUDIES = {
    "savar": {
        "source": ROOT / "raw/elevation/copernicus/savar_dem_30m.tif",
        "boundary": ROOT / "boundaries/savar_study_area.geojson",
        "crs": "EPSG:32646",
    },
    "bhayli": {
        "source": ROOT / "raw/elevation/copernicus/bhayli_dem_30m.tif",
        "boundary": ROOT / "boundaries/bhayli_study_area.geojson",
        "crs": "EPSG:32643",
    },
}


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


def process_study(study_id, config):
    print("\n" + "=" * 65)
    print("PROCESSING:", study_id.upper())
    print("=" * 65)

    source_path = config["source"]
    boundary_path = config["boundary"]
    target_crs = config["crs"]

    output_dir = ROOT / "processed" / study_id / "hydrology_terrain"
    output_dir.mkdir(parents=True, exist_ok=True)

    outputs = {
        "dem": output_dir / "dem_utm_30m.tif",
        "conditioned": output_dir / "dem_conditioned_30m.tif",
        "fill_depth": output_dir / "fill_depth_m.tif",
        "flow_direction": output_dir / "flow_direction_d8.tif",
        "accumulation": output_dir / "flow_accumulation_ha.tif",
        "summary": output_dir / "drainage_analysis.json",
    }

    existing = [str(p) for p in outputs.values() if p.exists()]
    if existing:
        raise FileExistsError(
            "Refusing to overwrite existing outputs:\n" + "\n".join(existing)
        )

    if not source_path.exists() or not boundary_path.exists():
        raise FileNotFoundError(
            f"Missing source DEM or boundary for {study_id}"
        )

    boundary = gpd.read_file(boundary_path).to_crs(target_crs)

    if boundary.empty:
        raise ValueError(f"Empty boundary for {study_id}")

    study_polygon = boundary.geometry.union_all()
    buffered_polygon = study_polygon.buffer(BUFFER_M)

    xmin, ymin, xmax, ymax = buffered_polygon.bounds

    # Align grid bounds to exact 30 m multiples.
    xmin = np.floor(xmin / CELL_SIZE) * CELL_SIZE
    ymin = np.floor(ymin / CELL_SIZE) * CELL_SIZE
    xmax = np.ceil(xmax / CELL_SIZE) * CELL_SIZE
    ymax = np.ceil(ymax / CELL_SIZE) * CELL_SIZE

    width = int(round((xmax - xmin) / CELL_SIZE))
    height = int(round((ymax - ymin) / CELL_SIZE))

    transform = Affine(
        CELL_SIZE, 0, xmin,
        0, -CELL_SIZE, ymax
    )

    print("Target CRS:", target_crs)
    print("Grid:", width, "x", height)
    print("Buffer:", BUFFER_M, "m")

    # Reproject original Copernicus DEM into buffered UTM grid.
    destination = np.full(
        (height, width),
        NODATA,
        dtype=np.float32,
    )

    with rasterio.open(source_path) as src:
        if src.crs is None:
            raise ValueError("Source DEM has no CRS")

        reproject(
            source=rasterio.band(src, 1),
            destination=destination,
            src_transform=src.transform,
            src_crs=src.crs,
            src_nodata=src.nodata,
            dst_transform=transform,
            dst_crs=target_crs,
            dst_nodata=NODATA,
            resampling=Resampling.bilinear,
            init_dest_nodata=True,
        )

    valid = np.isfinite(destination) & (destination != NODATA)

    if valid.sum() == 0:
        raise ValueError("No valid DEM pixels after reprojection")

    print("Valid DEM cells:", int(valid.sum()))

    write_raster(
        outputs["dem"],
        destination,
        transform,
        target_crs,
        NODATA,
        "float32",
    )

    # Explicitly condition depressions using PyFlwDir.
    # Default max_depth=-1 fills all depressions to their pour points.
    conditioned, d8 = pyflwdir.dem.fill_depressions(
        destination,
        nodata=NODATA,
        max_depth=-1.0,
        outlets="edge",
        connectivity=8,
    )

    fill_depth = np.full(destination.shape, NODATA, dtype=np.float32)
    fill_depth[valid] = np.maximum(
        conditioned[valid] - destination[valid],
        0.0,
    )

    write_raster(
        outputs["conditioned"],
        conditioned,
        transform,
        target_crs,
        NODATA,
        "float32",
    )

    write_raster(
        outputs["fill_depth"],
        fill_depth,
        transform,
        target_crs,
        NODATA,
        "float32",
    )

    # Build D8 flow-direction network.
    flow = pyflwdir.from_array(
        d8,
        ftype="d8",
        transform=transform,
        latlon=False,
    )

    # Upstream contributing area in hectares.
    accumulation = flow.upstream_area(unit="ha")

    write_raster(
        outputs["flow_direction"],
        d8,
        transform,
        target_crs,
        FLOW_NODATA,
        "uint8",
    )

    write_raster(
        outputs["accumulation"],
        accumulation,
        transform,
        target_crs,
        NODATA,
        "float32",
    )

    # Summarize only cells inside the actual study polygon.
    inside = geometry_mask(
        [study_polygon.__geo_interface__],
        out_shape=destination.shape,
        transform=transform,
        invert=True,
    )

    study_valid = inside & valid
    fill_valid = study_valid & (fill_depth != NODATA)
    accumulation_valid = study_valid & (accumulation != NODATA)

    elevations = destination[study_valid]
    fills = fill_depth[fill_valid]
    areas = accumulation[accumulation_valid]

    if len(elevations) == 0 or len(areas) == 0:
        raise ValueError("No valid cells inside study boundary")

    summary = {
        "study_id": study_id,
        "processed_utc": datetime.now(timezone.utc).isoformat(),
        "source": str(source_path),
        "source_crs": "EPSG:4326",
        "target_crs": target_crs,
        "resolution_m": CELL_SIZE,
        "processing_buffer_m": BUFFER_M,
        "algorithm": "PyFlwDir D8",
        "depression_conditioning": {
            "method": "PyFlwDir dem.fill_depressions",
            "max_depth": -1.0,
            "outlets": "edge",
            "connectivity": 8,
            "warning": (
                "All internal depressions are filled to pour points. "
                "This is a processing scenario, not proof that "
                "the depressions are artificial."
            ),
        },
        "study_area": {
            "valid_dem_cells": int(len(elevations)),
            "elevation_min_m": float(np.min(elevations)),
            "elevation_max_m": float(np.max(elevations)),
            "elevation_mean_m": float(np.mean(elevations)),
            "elevation_median_m": float(np.median(elevations)),
            "fill_depth_mean_m": float(np.mean(fills)),
            "fill_depth_max_m": float(np.max(fills)),
            "cells_with_fill_over_0_1m": int(np.sum(fills > 0.1)),
            "cells_with_fill_over_1m": int(np.sum(fills > 1.0)),
            "accumulation_max_ha": float(np.max(areas)),
            "accumulation_median_ha": float(np.median(areas)),
            "cells_over_1ha_contributing_area": int(np.sum(areas >= 1)),
            "cells_over_10ha_contributing_area": int(np.sum(areas >= 10)),
            "cells_over_100ha_contributing_area": int(np.sum(areas >= 100)),
        },
        "limitations": [
            "Terrain-derived flow is not observed flood extent or flood depth.",
            "D8 represents one downslope direction per cell.",
            "The 5 km processing buffer does not guarantee complete upstream catchments.",
            "Flow paths depend on DEM quality and depression conditioning.",
            "Buildings, roads, culverts, storm drains and embankments are not hydraulically represented.",
            "The model does not include rainfall, infiltration, discharge or water levels.",
            "Results should be interpreted as terrain-based drainage indicators.",
        ],
        "outputs": {key: str(path) for key, path in outputs.items()},
    }

    outputs["summary"].write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8",
    )

    print("\nRESULTS")
    print("Study valid cells:", len(elevations))
    print("Mean fill depth:", round(float(np.mean(fills)), 4), "m")
    print("Maximum fill depth:", round(float(np.max(fills)), 4), "m")
    print("Maximum contributing area:", round(float(np.max(areas)), 2), "ha")
    print("Cells >= 1 ha:", int(np.sum(areas >= 1)))
    print("Cells >= 10 ha:", int(np.sum(areas >= 10)))
    print("Cells >= 100 ha:", int(np.sum(areas >= 100)))
    print("Saved:", output_dir)


def main():
    for study_id, config in STUDIES.items():
        process_study(study_id, config)

    print("\nBOTH STUDIES COMPLETED")


if __name__ == "__main__":
    main()
