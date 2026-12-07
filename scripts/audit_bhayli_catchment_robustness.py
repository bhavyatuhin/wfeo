
from pathlib import Path
import json

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio

from rasterio.features import geometry_mask
from rasterio.warp import reproject, Resampling
from shapely.geometry import Point


ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

NEW_DIR = (
    DATA / "processed" / "bhayli" / "engineering"
    / "drainage_catchment_15km_mosaic_v1"
)

OLD_DIR = DATA / "processed" / "bhayli" / "hydrology_terrain"

BOUNDARY_FILE = DATA / "boundaries" / "bhayli_study_area.geojson"

OUTPUT_DIR = (
    DATA / "processed" / "bhayli" / "engineering"
    / "catchment_robustness_audit_v1"
)

CELL_SIZE = 30
TOP_N = 20


def main():

    if OUTPUT_DIR.exists():
        raise FileExistsError(
            f"Output exists; refusing to overwrite: {OUTPUT_DIR}"
        )

    new_path = NEW_DIR / "flow_accumulation_ha.tif"
    old_path = OLD_DIR / "flow_accumulation_ha.tif"

    for path in [new_path, old_path, BOUNDARY_FILE]:
        if not path.exists():
            raise FileNotFoundError(path)

    boundary = gpd.read_file(BOUNDARY_FILE)

    if boundary.empty or boundary.crs is None:
        raise ValueError("Invalid study boundary.")

    with rasterio.open(new_path) as new_ds:

        if new_ds.crs is None:
            raise ValueError("New accumulation raster has no CRS.")

        accumulation = new_ds.read(1)
        transform = new_ds.transform
        crs = new_ds.crs
        height, width = accumulation.shape

        valid = (
            np.isfinite(accumulation)
            & (accumulation != new_ds.nodata)
        )

        boundary = boundary.to_crs(crs)
        study_polygon = boundary.geometry.union_all()

        inside = geometry_mask(
            [study_polygon.__geo_interface__],
            out_shape=accumulation.shape,
            transform=transform,
            invert=True,
        )

        boundary_band_geom = (
            boundary.geometry.boundary.union_all()
            .buffer(CELL_SIZE * 1.5)
        )

        boundary_band = geometry_mask(
            [boundary_band_geom.__geo_interface__],
            out_shape=accumulation.shape,
            transform=transform,
            invert=True,
        )

        # Outer two rows/columns of the processing grid.
        outer_edge = np.zeros(accumulation.shape, dtype=bool)
        outer_edge[:2, :] = True
        outer_edge[-2:, :] = True
        outer_edge[:, :2] = True
        outer_edge[:, -2:] = True

        study_valid = inside & valid
        band_valid = boundary_band & valid
        edge_valid = outer_edge & valid

        # Compare previous 5 km accumulation with new 15 km
        # accumulation on the same 30 m grid.
        old_aligned = np.full(
            accumulation.shape,
            -9999.0,
            dtype=np.float32,
        )

        with rasterio.open(old_path) as old_ds:

            reproject(
                source=rasterio.band(old_ds, 1),
                destination=old_aligned,
                src_transform=old_ds.transform,
                src_crs=old_ds.crs,
                src_nodata=old_ds.nodata,
                dst_transform=transform,
                dst_crs=crs,
                dst_nodata=-9999.0,
                resampling=Resampling.nearest,
                init_dest_nodata=True,
            )

        comparison = (
            study_valid
            & np.isfinite(old_aligned)
            & (old_aligned != -9999.0)
        )

        old_values = old_aligned[comparison]
        new_values = accumulation[comparison]

        ratio = np.divide(
            new_values,
            old_values,
            out=np.full(new_values.shape, np.nan),
            where=old_values > 0,
        )

        def stats(values):
            if len(values) == 0:
                return {"count": 0}

            return {
                "count": int(len(values)),
                "minimum_ha": float(np.min(values)),
                "median_ha": float(np.median(values)),
                "p90_ha": float(np.percentile(values, 90)),
                "p95_ha": float(np.percentile(values, 95)),
                "p99_ha": float(np.percentile(values, 99)),
                "maximum_ha": float(np.max(values)),
                "cells_ge_10ha": int(np.sum(values >= 10)),
                "cells_ge_100ha": int(np.sum(values >= 100)),
            }

        print("=" * 72)
        print("B H A Y L I   C A T C H M E N T   R O B U S T N E S S")
        print("=" * 72)

        print("\nSTUDY AREA ACCUMULATION")
        print(json.dumps(stats(accumulation[study_valid]), indent=2))

        print("\nSTUDY BOUNDARY BAND")
        print(json.dumps(stats(accumulation[band_valid]), indent=2))

        print("\nOUTER PROCESSING GRID EDGE")
        print(json.dumps(stats(accumulation[edge_valid]), indent=2))

        print("\nOLD VS NEW MODEL COMPARISON")
        print("Comparable cells:", int(comparison.sum()))

        if comparison.any():
            print("Old model:")
            print(json.dumps(stats(old_values), indent=2))

            print("New model:")
            print(json.dumps(stats(new_values), indent=2))

            print("Median new / old ratio:", float(np.nanmedian(ratio)))
            print("90th percentile ratio:", float(np.nanpercentile(ratio, 90)))
            print("Cells where new accumulation exceeds old by >10%:",
                  int(np.sum(new_values > old_values * 1.10)))
        else:
            print("No overlapping valid cells found.")

        # Rank cells inside the study area.
        rows, cols = np.where(study_valid)

        order = np.argsort(
            accumulation[rows, cols]
        )[::-1][:TOP_N]

        records = []

        for rank, index in enumerate(order, start=1):

            row = int(rows[index])
            col = int(cols[index])

            x, y = rasterio.transform.xy(
                transform, row, col, offset="center"
            )

            point = gpd.GeoSeries(
                [Point(x, y)], crs=crs
            ).to_crs("EPSG:4326").iloc[0]

            edge_distance = min(
                row,
                col,
                height - 1 - row,
                width - 1 - col,
            ) * CELL_SIZE

            records.append({
                "rank": rank,
                "row": row,
                "col": col,
                "easting_m": x,
                "northing_m": y,
                "longitude": point.x,
                "latitude": point.y,
                "accumulation_ha": float(accumulation[row, col]),
                "distance_to_grid_edge_m": edge_distance,
                "within_boundary_band": bool(boundary_band[row, col]),
                "old_accumulation_ha": (
                    float(old_aligned[row, col])
                    if old_aligned[row, col] != -9999.0
                    else None
                ),
            })

        OUTPUT_DIR.mkdir(parents=True)

        pd.DataFrame(records).to_csv(
            OUTPUT_DIR / "top_20_study_area_flow_cells.csv",
            index=False,
        )

        report = {
            "study_area": stats(accumulation[study_valid]),
            "study_boundary_band": stats(accumulation[band_valid]),
            "outer_processing_grid_edge": stats(accumulation[edge_valid]),
            "comparison": {
                "comparable_cells": int(comparison.sum()),
                "median_new_old_ratio": (
                    float(np.nanmedian(ratio))
                    if comparison.any() else None
                ),
                "p90_new_old_ratio": (
                    float(np.nanpercentile(ratio, 90))
                    if comparison.any() else None
                ),
                "cells_new_exceeds_old_by_10_percent": (
                    int(np.sum(new_values > old_values * 1.10))
                    if comparison.any() else None
                ),
            },
            "interpretation": (
                "Terrain-derived contributing-area audit only. "
                "Not observed flood discharge or confirmed drainage."
            ),
        }

        (OUTPUT_DIR / "robustness_audit_summary.json").write_text(
            json.dumps(report, indent=2),
            encoding="utf-8",
        )

        print("\nTOP 20 LOCATIONS:")
        print(pd.DataFrame(records).to_string(index=False))

        print("\nOUTPUT:", OUTPUT_DIR)
        print("Audit completed. No source data modified.")


if __name__ == "__main__":
    main()
