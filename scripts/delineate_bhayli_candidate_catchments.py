from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import numpy as np
import pyflwdir
import rasterio
from pyproj import Transformer
from rasterio.features import shapes
from shapely.geometry import Point, shape
from shapely.ops import unary_union


ROOT = Path(__file__).resolve().parents[1]
ENGINEERING = ROOT / "data/processed/bhayli/engineering"
SCENARIO_ROOT = ENGINEERING / "conditioning_sensitivity_15km_v1"
CANDIDATES_FILE = (
    ENGINEERING / "candidate_site_prioritisation_v1" / "candidate_sites_30m.geojson"
)
ROAD_FLOW_CELLS_FILE = (
    ENGINEERING / "drainage_catchment_15km_mosaic_v1"
    / "candidate_road_flow_intersection_cells.geojson"
)
FREQUENCY_10HA_FILE = SCENARIO_ROOT / "scenario_frequency_ge_10ha.tif"
FREQUENCY_100HA_FILE = SCENARIO_ROOT / "scenario_frequency_ge_100ha.tif"
OUTPUT_DIR = ENGINEERING / "candidate_catchment_delineation_v1"

SCENARIOS = {
    "fill_0_5m": 0.5,
    "fill_1_0m": 1.0,
    "fill_2_0m": 2.0,
    "fill_unlimited": -1.0,
}
CANDIDATE_IDS = [
    "BHY-30M-C29FA48608",
    "BHY-30M-C6941365ED",
    "BHY-30M-37070D13C7",
]
VECTOR_SIMPLIFY_M = 15.0
MAX_SNAP_DISTANCE_M = 90.0
AREA_MATCH_TOLERANCE_PCT = 5.0


def write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def raster_valid_mask(flow_dir: np.ndarray, flow_nodata: float | int | None) -> np.ndarray:
    valid = np.ones(flow_dir.shape, dtype=bool)
    if flow_nodata is not None:
        valid &= flow_dir != flow_nodata
    # PyFlwDir validates the D8 direction codes; zero is retained as a possible pit code.
    return valid


def polygonize_basin(mask: np.ndarray, transform):
    parts = [
        shape(geometry)
        for geometry, value in shapes(
            mask.astype(np.uint8),
            mask=mask,
            transform=transform,
            connectivity=8,
        )
        if int(value) == 1
    ]
    if not parts:
        raise ValueError("Basin mask could not be polygonized.")
    geom = unary_union(parts)
    simplified = geom.simplify(VECTOR_SIMPLIFY_M, preserve_topology=True)
    return simplified if not simplified.is_empty and simplified.is_valid else geom


def touches_grid_edge(mask: np.ndarray) -> bool:
    return bool(
        mask[0, :].any()
        or mask[-1, :].any()
        or mask[:, 0].any()
        or mask[:, -1].any()
    )


def main() -> None:
    if OUTPUT_DIR.exists():
        raise FileExistsError(
            f"Output already exists; refusing to overwrite: {OUTPUT_DIR}"
        )
    if not CANDIDATES_FILE.is_file():
        raise FileNotFoundError(CANDIDATES_FILE)

    candidates = gpd.read_file(CANDIDATES_FILE)
    if candidates.empty or candidates.crs is None:
        raise ValueError("Candidate GeoJSON is empty or has no CRS.")
    candidates = candidates[candidates["candidate_id"].isin(CANDIDATE_IDS)].copy()
    candidates_by_id = {row["candidate_id"]: row for _, row in candidates.iterrows()}
    missing = [candidate_id for candidate_id in CANDIDATE_IDS if candidate_id not in candidates_by_id]
    if missing:
        raise ValueError(f"Required priority candidates missing: {missing}")

    # Use one common grid for every scenario; never resample D8 flow directions.
    reference_path = SCENARIO_ROOT / "fill_0_5m" / "flow_direction_d8.tif"
    with rasterio.open(reference_path) as ref:
        if ref.crs is None:
            raise ValueError("Reference flow-direction raster has no CRS.")
        reference = {
            "crs": ref.crs,
            "transform": ref.transform,
            "width": ref.width,
            "height": ref.height,
            "resolution": ref.res,
            "nodata": ref.nodata,
        }
    if not reference["crs"].is_projected:
        raise ValueError(f"Expected projected metric CRS, got {reference['crs']}")
    if abs(reference["resolution"][0] - 30) > 0.01 or abs(reference["resolution"][1] - 30) > 0.01:
        raise ValueError(f"Expected 30 m grid, got {reference['resolution']}")

    transformer = Transformer.from_crs(candidates.crs, reference["crs"], always_xy=True)
    projected_points = {}
    for candidate_id, feature in candidates_by_id.items():
        point = feature.geometry
        if point is None or point.is_empty or point.geom_type != "Point":
            raise ValueError(f"{candidate_id} does not have a point geometry.")
        x, y = transformer.transform(point.x, point.y)
        projected_points[candidate_id] = (float(x), float(y))

    # Candidate points are representative road-screening locations, not surveyed outlets.
    # Snap to the nearest mapped road/flow-overlap cell that persists across scenarios.
    road_flow_cells = gpd.read_file(ROAD_FLOW_CELLS_FILE)
    if road_flow_cells.empty or road_flow_cells.crs is None:
        raise ValueError("Road/flow intersection layer is empty or has no CRS.")
    road_flow_cells = road_flow_cells.to_crs(reference["crs"])
    road_flow_cells = (
        road_flow_cells.sort_values("accumulation_ha", ascending=False)
        .drop_duplicates(subset=["row", "col"])
        .copy()
    )

    with rasterio.open(FREQUENCY_10HA_FILE) as freq10_ds, rasterio.open(FREQUENCY_100HA_FILE) as freq100_ds:
        for label, ds in (("10 ha frequency", freq10_ds), ("100 ha frequency", freq100_ds)):
            if (
                ds.crs != reference["crs"]
                or ds.transform != reference["transform"]
                or ds.width != reference["width"]
                or ds.height != reference["height"]
            ):
                raise ValueError(f"{label} raster does not match the D8 grid.")
        freq10 = freq10_ds.read(1)
        freq100 = freq100_ds.read(1)

    flow_rows = road_flow_cells["row"].astype(int).to_numpy()
    flow_cols = road_flow_cells["col"].astype(int).to_numpy()
    in_grid = (
        (flow_rows >= 0) & (flow_rows < reference["height"])
        & (flow_cols >= 0) & (flow_cols < reference["width"])
    )
    if not in_grid.all():
        raise ValueError("Road/flow intersection layer contains cells outside the raster grid.")
    road_flow_cells["frequency_ge_10ha"] = freq10[flow_rows, flow_cols]
    road_flow_cells["frequency_ge_100ha"] = freq100[flow_rows, flow_cols]

    outlet_info = {}
    for candidate_id in CANDIDATE_IDS:
        zone_classes = str(candidates_by_id[candidate_id].get("zone_classes", ""))
        if "CORE_10HA_ALL_4_SCENARIOS" in zone_classes:
            robust = (
                (road_flow_cells["frequency_ge_10ha"] == 4)
                | (road_flow_cells["frequency_ge_100ha"] >= 3)
            )
        else:
            robust = road_flow_cells["frequency_ge_100ha"] >= 3
        eligible = road_flow_cells.loc[robust].copy()
        if eligible.empty:
            raise ValueError(f"No cross-scenario robust road/flow cell is available for {candidate_id}.")
        candidate_x, candidate_y = projected_points[candidate_id]
        candidate_point = Point(candidate_x, candidate_y)
        eligible["_snap_distance_m"] = eligible.geometry.distance(candidate_point)
        nearest = eligible.sort_values(
            ["_snap_distance_m", "accumulation_ha"],
            ascending=[True, False],
        ).iloc[0]
        snap_distance = float(nearest["_snap_distance_m"])
        if snap_distance > MAX_SNAP_DISTANCE_M:
            raise ValueError(
                f"{candidate_id} has no robust road/flow outlet within "
                f"{MAX_SNAP_DISTANCE_M:.0f} m (nearest={snap_distance:.2f} m)."
            )
        outlet_info[candidate_id] = {
            "row": int(nearest["row"]),
            "col": int(nearest["col"]),
            "snap_distance_m": snap_distance,
            "frequency_ge_10ha": int(nearest["frequency_ge_10ha"]),
            "frequency_ge_100ha": int(nearest["frequency_ge_100ha"]),
        }

    scenario_masks: dict[str, dict[str, np.ndarray]] = {
        candidate_id: {} for candidate_id in CANDIDATE_IDS
    }
    scenario_rows: list[dict] = []
    polygon_features: list[dict] = []
    outlet_features: list[dict] = []

    for scenario_name, fill_limit_m in SCENARIOS.items():
        scenario_dir = SCENARIO_ROOT / scenario_name
        flow_path = scenario_dir / "flow_direction_d8.tif"
        accumulation_path = scenario_dir / "flow_accumulation_ha.tif"
        for path in (flow_path, accumulation_path):
            if not path.is_file():
                raise FileNotFoundError(path)

        with rasterio.open(flow_path) as flow_ds, rasterio.open(accumulation_path) as acc_ds:
            for label, ds in (("flow direction", flow_ds), ("accumulation", acc_ds)):
                if (
                    ds.crs != reference["crs"]
                    or ds.transform != reference["transform"]
                    or ds.width != reference["width"]
                    or ds.height != reference["height"]
                ):
                    raise ValueError(f"{scenario_name} {label} grid does not match the reference grid.")

            flow_dir = flow_ds.read(1)
            accumulation = acc_ds.read(1).astype(np.float64)
            valid = raster_valid_mask(flow_dir, flow_ds.nodata)
            if acc_ds.nodata is not None:
                valid &= accumulation != acc_ds.nodata
            valid &= np.isfinite(accumulation)
            if not valid.any():
                raise ValueError(f"No valid D8 cells in {scenario_name}.")

            flw = pyflwdir.from_array(
                flow_dir,
                ftype="d8",
                transform=flow_ds.transform,
                latlon=False,
                mask=valid,
                check_ftype=True,
            )

            pixel_area_ha = abs(
                flow_ds.transform.a * flow_ds.transform.e
                - flow_ds.transform.b * flow_ds.transform.d
            ) / 10000.0

            for candidate_id in CANDIDATE_IDS:
                outlet = outlet_info[candidate_id]
                row, col = outlet["row"], outlet["col"]
                if not valid[row, col]:
                    raise ValueError(
                        f"Snapped outlet for {candidate_id} is nodata/invalid in {scenario_name}."
                    )
                x, y = rasterio.transform.xy(
                    flow_ds.transform, row, col, offset="center"
                )

                outlet_idx = int(row * flow_ds.width + col)
                basin_ids = flw.basins(
                    idxs=np.asarray([outlet_idx], dtype=np.int64),
                    ids=np.asarray([1], dtype=np.uint32),
                )
                basin_mask = basin_ids == 1
                cell_count = int(basin_mask.sum())
                if cell_count == 0 or not basin_mask[row, col]:
                    raise ValueError(f"Empty or invalid basin for {candidate_id} in {scenario_name}.")

                delineated_area_ha = cell_count * pixel_area_ha
                outlet_accumulation_ha = float(accumulation[row, col])
                area_difference_pct = (
                    abs(delineated_area_ha - outlet_accumulation_ha)
                    / outlet_accumulation_ha * 100.0
                    if outlet_accumulation_ha > 0
                    else None
                )
                edge_truncated = touches_grid_edge(basin_mask)

                scenario_masks[candidate_id][scenario_name] = basin_mask
                scenario_rows.append({
                    "candidate_id": candidate_id,
                    "priority_tier": str(candidates_by_id[candidate_id]["priority_tier"]),
                    "scenario": scenario_name,
                    "fill_limit_m": fill_limit_m,
                    "outlet_row": int(row),
                    "outlet_col": int(col),
                    "outlet_x_m": x,
                    "outlet_y_m": y,
                    "snap_distance_m": outlet["snap_distance_m"],
                    "scenario_frequency_ge_10ha": outlet["frequency_ge_10ha"],
                    "scenario_frequency_ge_100ha": outlet["frequency_ge_100ha"],
                    "outlet_accumulation_ha": outlet_accumulation_ha,
                    "cell_count": cell_count,
                    "cell_area_ha": pixel_area_ha,
                    "delineated_area_ha": delineated_area_ha,
                    "area_accumulation_difference_pct": area_difference_pct,
                    "area_accumulation_match_within_5pct": (
                        area_difference_pct is not None
                        and area_difference_pct <= AREA_MATCH_TOLERANCE_PCT
                    ),
                    "touches_processing_grid_edge": edge_truncated,
                    "outlet_accumulation_ge_10ha": outlet_accumulation_ha >= 10.0,
                    "outlet_accumulation_ge_100ha": outlet_accumulation_ha >= 100.0,
                    "delineation_method": "PyFlwDir D8 upstream basin at nearest robust road/flow-overlap cell",
                })

                basin_geom = polygonize_basin(basin_mask, flow_ds.transform)
                polygon_features.append({
                    "candidate_id": candidate_id,
                    "priority_tier": str(candidates_by_id[candidate_id]["priority_tier"]),
                    "scenario": scenario_name,
                    "fill_limit_m": fill_limit_m,
                    "delineated_area_ha": delineated_area_ha,
                    "outlet_accumulation_ha": outlet_accumulation_ha,
                    "area_accumulation_difference_pct": area_difference_pct,
                    "touches_processing_grid_edge": edge_truncated,
                    "geometry": basin_geom,
                })

                outlet_features.append({
                    "candidate_id": candidate_id,
                    "scenario": scenario_name,
                    "fill_limit_m": fill_limit_m,
                    "outlet_accumulation_ha": outlet_accumulation_ha,
                    "snap_distance_m": outlet["snap_distance_m"],
                    "geometry": Point(x, y),
                })

    # Compare catchment footprints across the four conditioning assumptions.
    comparison_rows: list[dict] = []
    candidate_summaries: dict[str, dict] = {}
    for candidate_id in CANDIDATE_IDS:
        masks = scenario_masks[candidate_id]
        areas = {
            scenario: float(mask.sum()) * pixel_area_ha
            for scenario, mask in masks.items()
        }
        ious = []
        for i, scenario_a in enumerate(SCENARIOS):
            for scenario_b in list(SCENARIOS)[i + 1:]:
                a = masks[scenario_a]
                b = masks[scenario_b]
                union_count = int(np.logical_or(a, b).sum())
                intersection_count = int(np.logical_and(a, b).sum())
                iou = intersection_count / union_count if union_count else 0.0
                ious.append(iou)
                comparison_rows.append({
                    "candidate_id": candidate_id,
                    "scenario_a": scenario_a,
                    "scenario_b": scenario_b,
                    "intersection_over_union": iou,
                    "intersection_cells": intersection_count,
                    "union_cells": union_count,
                })

        area_values = list(areas.values())
        candidate_summaries[candidate_id] = {
            "priority_tier": str(candidates_by_id[candidate_id]["priority_tier"]),
            "road_ids": str(candidates_by_id[candidate_id].get("osm_road_ids", "")),
            "candidate_longitude": float(candidates_by_id[candidate_id].geometry.x),
            "candidate_latitude": float(candidates_by_id[candidate_id].geometry.y),
            "snapped_outlet_row": outlet_info[candidate_id]["row"],
            "snapped_outlet_col": outlet_info[candidate_id]["col"],
            "snap_distance_m": outlet_info[candidate_id]["snap_distance_m"],
            "scenario_frequency_ge_10ha": outlet_info[candidate_id]["frequency_ge_10ha"],
            "scenario_frequency_ge_100ha": outlet_info[candidate_id]["frequency_ge_100ha"],
            "area_by_scenario_ha": areas,
            "minimum_area_ha": min(area_values),
            "median_area_ha": float(np.median(area_values)),
            "maximum_area_ha": max(area_values),
            "area_range_ha": max(area_values) - min(area_values),
            "minimum_pairwise_iou": min(ious),
            "median_pairwise_iou": float(np.median(ious)),
            "maximum_pairwise_iou": max(ious),
            "edge_truncated_scenarios": [
                row["scenario"] for row in scenario_rows
                if row["candidate_id"] == candidate_id
                and row["touches_processing_grid_edge"]
            ],
            "interpretation": (
                "Terrain-derived D8 contributing area at a candidate road-screening point. "
                "Not a surveyed watershed, measured discharge, observed flood extent, "
                "or proof of a culvert or hydraulic crossing."
            ),
        }

    # Compare catchments belonging to different road candidates. Nearby sites may
    # drain to the same network, so their contributing areas must not be double-counted.
    candidate_overlap_rows: list[dict] = []
    candidate_overlap_summary: dict[str, list[dict]] = {}
    for scenario_name in SCENARIOS:
        scenario_pairs = []
        for i, candidate_a in enumerate(CANDIDATE_IDS):
            for candidate_b in CANDIDATE_IDS[i + 1:]:
                mask_a = scenario_masks[candidate_a][scenario_name]
                mask_b = scenario_masks[candidate_b][scenario_name]
                intersection = int(np.logical_and(mask_a, mask_b).sum())
                union = int(np.logical_or(mask_a, mask_b).sum())
                count_a = int(mask_a.sum())
                count_b = int(mask_b.sum())
                record = {
                    "scenario": scenario_name,
                    "candidate_a": candidate_a,
                    "candidate_b": candidate_b,
                    "intersection_cells": intersection,
                    "union_cells": union,
                    "intersection_over_union": intersection / union if union else 0.0,
                    "overlap_pct_of_candidate_a": intersection / count_a * 100.0 if count_a else 0.0,
                    "overlap_pct_of_candidate_b": intersection / count_b * 100.0 if count_b else 0.0,
                }
                candidate_overlap_rows.append(record)
                scenario_pairs.append(record)
        candidate_overlap_summary[scenario_name] = scenario_pairs

    OUTPUT_DIR.mkdir(parents=True, exist_ok=False)
    crs_wgs84 = "EPSG:4326"
    gpd.GeoDataFrame(
        polygon_features,
        geometry="geometry",
        crs=reference["crs"],
    ).to_crs(crs_wgs84).to_file(
        OUTPUT_DIR / "candidate_catchments_by_scenario.geojson",
        driver="GeoJSON",
    )
    gpd.GeoDataFrame(
        outlet_features,
        geometry="geometry",
        crs=reference["crs"],
    ).to_crs(crs_wgs84).to_file(
        OUTPUT_DIR / "candidate_outlets_by_scenario.geojson",
        driver="GeoJSON",
    )

    with (OUTPUT_DIR / "scenario_metrics.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(scenario_rows[0]))
        writer.writeheader()
        writer.writerows(scenario_rows)

    with (OUTPUT_DIR / "scenario_comparison.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(comparison_rows[0]))
        writer.writeheader()
        writer.writerows(comparison_rows)

    with (OUTPUT_DIR / "candidate_overlap.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(candidate_overlap_rows[0]))
        writer.writeheader()
        writer.writerows(candidate_overlap_rows)

    summary = {
        "project": "WFEO 2027 Challenge 4",
        "study_area": "Bhayli, Vadodara, India",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "method": "PyFlwDir D8 upstream basin delineation at a fixed, cross-scenario-persistent road/flow-overlap cell",
        "flow_direction_source": "Four existing D8 flow-direction rasters from the conditioning sensitivity analysis",
        "outlet_screening_source": str(ROAD_FLOW_CELLS_FILE.relative_to(ROOT)),
        "scenario_frequency_sources": [
            str(FREQUENCY_10HA_FILE.relative_to(ROOT)),
            str(FREQUENCY_100HA_FILE.relative_to(ROOT)),
        ],
        "accumulation_source": "Matching flow accumulation rasters, used for independent area consistency checks",
        "crs": str(reference["crs"]),
        "resolution_m": [float(reference["resolution"][0]), float(reference["resolution"][1])],
        "grid": {
            "width": reference["width"],
            "height": reference["height"],
            "transform": list(reference["transform"])[:6],
        },
        "outlet_method": (
            "Each representative road-screening point is snapped to the nearest cell in the "
            "mapped road/flow-overlap layer that also meets the candidate's cross-scenario "
            "persistence rule (10 ha in all four scenarios or 100 ha in at least three). "
            "Maximum snap distance is 90 m; selected row/column is held fixed across all "
            "four D8 conditioning scenarios."
        ),
        "vector_simplification_tolerance_m": VECTOR_SIMPLIFY_M,
        "area_consistency_tolerance_pct": AREA_MATCH_TOLERANCE_PCT,
        "scenarios": {
            name: {"maximum_fill_depth_m": limit}
            for name, limit in SCENARIOS.items()
        },
        "candidates": candidate_summaries,
        "candidate_overlap_by_scenario": candidate_overlap_summary,
        "limitations": [
            "Catchments are terrain-derived D8 upstream areas, not field-surveyed watersheds.",
            "The 30 m DEM cannot resolve roadside drains, culverts, kerbs or road embankment levels.",
            "Depression-conditioning assumptions can materially alter flow paths and catchment boundaries.",
            "Any basin touching the processing-grid edge may be truncated by the finite DEM extent.",
            "The analysis does not simulate rainfall, infiltration, runoff generation, water depth or discharge.",
            "A candidate point is a representative road-screening coordinate, not a surveyed drainage structure.",
            "Catchment polygons are simplified for vector display; reported areas are calculated from original raster cells.",
        ],
        "outputs": [
            "candidate_catchments_by_scenario.geojson",
            "candidate_outlets_by_scenario.geojson",
            "scenario_metrics.csv",
            "scenario_comparison.csv",
            "candidate_overlap.csv",
        ],
    }
    write_json(OUTPUT_DIR / "delineation_summary.json", summary)

    print("Bhayli candidate catchment delineation completed.")
    print(f"Output directory: {OUTPUT_DIR}")
    for candidate_id, result in candidate_summaries.items():
        print(
            f"{candidate_id}: area range {result['minimum_area_ha']:.2f}–"
            f"{result['maximum_area_ha']:.2f} ha; "
            f"median pairwise IoU {result['median_pairwise_iou']:.3f}; "
            f"edge-truncated scenarios: {result['edge_truncated_scenarios']}"
        )


if __name__ == "__main__":
    main()
