from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.windows import Window
from shapely.geometry import Point

ROOT = Path(__file__).resolve().parents[1]
ENGINEERING = ROOT / "data/processed/bhayli/engineering"
SCENARIO_ROOT = ENGINEERING / "conditioning_sensitivity_15km_v1"
CANDIDATES = ENGINEERING / "candidate_site_prioritisation_v1/candidate_sites_30m.geojson"
DELINEATION = ENGINEERING / "candidate_catchment_delineation_v2/delineation_summary.json"
WATERWAYS = ROOT / "data/processed/bhayli/hydrology_audit/bhayli_surrounding_waterways.geojson"
WATERBODIES = ROOT / "data/processed/bhayli/hydrology_audit/bhayli_water_features_1km.geojson"
OUTPUT = ENGINEERING / "p1_outlet_sensitivity_audit_v1"

SCENARIOS = ("fill_0_5m", "fill_1_0m", "fill_2_0m", "fill_unlimited")
CANDIDATE_IDS = (
    "BHY-30M-C29FA48608",
    "BHY-30M-C6941365ED",
    "BHY-30M-37070D13C7",
)
WINDOW_RADIUS_M = 500.0
FILL_FLAGS_M = (0.10, 0.30, 0.50)
EXPECTED_CRS = "EPSG:32643"


def read_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as stream:
        return json.load(stream)


def safe_float(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if np.isfinite(number) else None


def load_context(path: Path, target_crs: str) -> gpd.GeoDataFrame:
    if not path.is_file():
        return gpd.GeoDataFrame(geometry=[], crs=target_crs)
    frame = gpd.read_file(path)
    if frame.empty:
        return gpd.GeoDataFrame(geometry=[], crs=target_crs)
    if frame.crs is None:
        raise ValueError(f"Context layer has no CRS: {path}")
    return frame.to_crs(target_crs)


def window_for(row: int, col: int, radius_cells: int, height: int, width: int) -> Window:
    row0 = max(0, row - radius_cells)
    col0 = max(0, col - radius_cells)
    row1 = min(height, row + radius_cells + 1)
    col1 = min(width, col + radius_cells + 1)
    return Window(col0, row0, col1 - col0, row1 - row0)


def raster_window(path: Path, window: Window) -> tuple[np.ndarray, dict[str, Any]]:
    with rasterio.open(path) as dataset:
        values = dataset.read(1, window=window)
        return values, {
            "crs": dataset.crs,
            "transform": dataset.transform,
            "nodata": dataset.nodata,
            "resolution": dataset.res,
            "width": dataset.width,
            "height": dataset.height,
        }


def valid_values(array: np.ndarray, nodata: float | int | None) -> np.ndarray:
    mask = np.isfinite(array)
    if nodata is not None:
        mask &= array != nodata
    return array[mask]


def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite existing audit: {OUTPUT}")
    for path in (CANDIDATES, DELINEATION):
        if not path.is_file():
            raise FileNotFoundError(path)

    delineation = read_json(DELINEATION)
    candidates = gpd.read_file(CANDIDATES)
    if candidates.empty or candidates.crs is None:
        raise ValueError("Candidate site layer is empty or lacks CRS.")
    candidates = candidates[candidates["candidate_id"].isin(CANDIDATE_IDS)].copy()
    by_id = {str(row["candidate_id"]): row for _, row in candidates.iterrows()}
    missing = [candidate_id for candidate_id in CANDIDATE_IDS if candidate_id not in by_id]
    if missing:
        raise ValueError(f"Missing required P1 candidates: {missing}")

    with rasterio.open(SCENARIO_ROOT / SCENARIOS[0] / "flow_direction_d8.tif") as reference:
        if reference.crs is None or reference.crs.to_string() != EXPECTED_CRS:
            raise ValueError(f"Expected {EXPECTED_CRS}; got {reference.crs}")
        if not reference.crs.is_projected or abs(reference.res[0] - 30) > 0.01:
            raise ValueError("Expected a projected 30 m reference grid.")
        grid = {
            "crs": reference.crs.to_string(),
            "transform": reference.transform,
            "width": reference.width,
            "height": reference.height,
            "nodata": reference.nodata,
        }

    waterways = load_context(WATERWAYS, EXPECTED_CRS)
    waterbodies = load_context(WATERBODIES, EXPECTED_CRS)
    rows: list[dict[str, Any]] = []
    features: list[dict[str, Any]] = []

    for candidate_id in CANDIDATE_IDS:
        candidate = by_id[candidate_id]
        candidate_point = gpd.GeoSeries([candidate.geometry], crs=candidates.crs).to_crs(EXPECTED_CRS).iloc[0]
        candidate_summary = delineation["candidates"][candidate_id]
        outlet_row = int(candidate_summary["snapped_outlet_row"])
        outlet_col = int(candidate_summary["snapped_outlet_col"])
        radius_cells = int(round(WINDOW_RADIUS_M / 30.0))
        window = window_for(outlet_row, outlet_col, radius_cells, grid["height"], grid["width"])

        scenario_arrays: dict[str, dict[str, np.ndarray]] = {}
        scenario_nodata: dict[str, dict[str, float | int | None]] = {}
        for scenario in SCENARIOS:
            base = SCENARIO_ROOT / scenario
            for variable, filename in (
                ("flow_direction", "flow_direction_d8.tif"),
                ("accumulation", "flow_accumulation_ha.tif"),
                ("fill_depth", "fill_depth_m.tif"),
                ("conditioned_dem", "conditioned_dem.tif"),
            ):
                array, metadata = raster_window(base / filename, window)
                if (
                    metadata["crs"].to_string() != grid["crs"]
                    or metadata["width"] != grid["width"]
                    or metadata["height"] != grid["height"]
                    or metadata["transform"] != grid["transform"]
                ):
                    raise ValueError(f"Grid mismatch: {scenario}/{filename}")
                scenario_arrays.setdefault(scenario, {})[variable] = array
                scenario_nodata.setdefault(scenario, {})[variable] = metadata["nodata"]

        local_rows: dict[str, Any] = {}
        for scenario in SCENARIOS:
            arrays = scenario_arrays[scenario]
            flow = arrays["flow_direction"]
            acc = arrays["accumulation"].astype(float)
            fill = arrays["fill_depth"].astype(float)
            dem = arrays["conditioned_dem"].astype(float)
            nodata_flow = scenario_nodata[scenario]["flow_direction"]
            nodata_float = scenario_nodata[scenario]["fill_depth"]
            valid_flow = np.isfinite(flow)
            if nodata_flow is not None:
                valid_flow &= flow != nodata_flow
            valid_fill = np.isfinite(fill)
            if nodata_float is not None:
                valid_fill &= fill != nodata_float
            valid_dem = np.isfinite(dem)
            if nodata_float is not None:
                valid_dem &= dem != nodata_float
            valid_acc = np.isfinite(acc)
            acc_nodata = scenario_nodata[scenario]["accumulation"]
            if acc_nodata is not None:
                valid_acc &= acc != acc_nodata

            fill_valid = fill[valid_fill]
            dem_valid = dem[valid_dem]
            fill_stats = {
                f"area_fraction_fill_gt_{threshold:.2f}m": (
                    float(np.mean(fill_valid > threshold)) if fill_valid.size else None
                )
                for threshold in FILL_FLAGS_M
            }
            local_rows[scenario] = {
                "outlet_flow_direction_code": int(flow[radius_cells, radius_cells]) if flow.shape[0] > radius_cells and flow.shape[1] > radius_cells and valid_flow[radius_cells, radius_cells] else None,
                "outlet_accumulation_ha": safe_float(acc[radius_cells, radius_cells]) if valid_acc[radius_cells, radius_cells] else None,
                "local_valid_flow_cells": int(valid_flow.sum()),
                "local_valid_dem_cells": int(valid_dem.sum()),
                "local_dem_min_m": safe_float(np.min(dem_valid)) if dem_valid.size else None,
                "local_dem_max_m": safe_float(np.max(dem_valid)) if dem_valid.size else None,
                "local_dem_relief_m": safe_float(np.max(dem_valid) - np.min(dem_valid)) if dem_valid.size else None,
                "local_fill_mean_m": safe_float(np.mean(fill_valid)) if fill_valid.size else None,
                "local_fill_max_m": safe_float(np.max(fill_valid)) if fill_valid.size else None,
                **fill_stats,
            }

        flow_arrays = [scenario_arrays[name]["flow_direction"] for name in SCENARIOS]
        common_valid = np.ones(flow_arrays[0].shape, dtype=bool)
        for scenario in SCENARIOS:
            values = scenario_arrays[scenario]["flow_direction"]
            nodata = scenario_nodata[scenario]["flow_direction"]
            common_valid &= np.isfinite(values)
            if nodata is not None:
                common_valid &= values != nodata
        stack = np.stack(flow_arrays, axis=0)
        unique_count = np.zeros(stack.shape[1:], dtype=np.uint8)
        for index in range(stack.shape[1]):
            pass
        for index in range(stack.shape[2]):
            pass
        # Count cells whose D8 code is identical in all four conditioning scenarios.
        stable = common_valid & np.all(stack == stack[0], axis=0)
        stable_fraction = float(stable.sum() / common_valid.sum()) if common_valid.any() else None
        outlet_codes = {
            scenario: local_rows[scenario]["outlet_flow_direction_code"]
            for scenario in SCENARIOS
        }
        outlet_code_values = [value for value in outlet_codes.values() if value is not None]
        outlet_direction_stable = len(outlet_code_values) == len(SCENARIOS) and len(set(outlet_code_values)) == 1

        waterway_distance = None
        waterway_attributes: dict[str, Any] = {}
        if not waterways.empty:
            distances = waterways.geometry.distance(candidate_point)
            nearest_index = distances.idxmin()
            nearest = waterways.loc[nearest_index]
            waterway_distance = float(distances.loc[nearest_index])
            for field in ("name", "waterway", "osm_id", "osm_type", "bridge", "tunnel", "layer"):
                if field in waterways.columns:
                    value = nearest.get(field)
                    if value is not None and not (isinstance(value, float) and np.isnan(value)):
                        waterway_attributes[field] = str(value)

        waterbody_distance = None
        if not waterbodies.empty:
            waterbody_distance = float(waterbodies.geometry.distance(candidate_point).min())

        metric = {
            "candidate_id": candidate_id,
            "osm_road_ids": str(candidate_summary.get("road_ids", "")),
            "candidate_lon": float(candidate_summary["candidate_longitude"]),
            "candidate_lat": float(candidate_summary["candidate_latitude"]),
            "outlet_row": outlet_row,
            "outlet_col": outlet_col,
            "candidate_to_outlet_snap_m": float(candidate_summary["snap_distance_m"]),
            "local_window_radius_m": WINDOW_RADIUS_M,
            "local_window_cells": int(common_valid.sum()),
            "d8_direction_stable_fraction_all_four": stable_fraction,
            "outlet_direction_stable_all_four": bool(outlet_direction_stable),
            "outlet_d8_codes_by_scenario": outlet_codes,
            "nearest_mapped_waterway_distance_m": waterway_distance,
            "nearest_mapped_waterway_attributes": waterway_attributes,
            "nearest_mapped_waterbody_distance_m": waterbody_distance,
            **{
                f"{scenario}_{key}": value
                for scenario, values in local_rows.items()
                for key, value in values.items()
            },
            "engineering_interpretation": (
                "Local terrain-routing sensitivity diagnostic only. OSM water features are "
                "mapped context, not surveyed drains. No culvert, invert, capacity, discharge, "
                "flood depth, road overtopping or observed closure is inferred."
            ),
        }
        rows.append(metric)

        snapped_x, snapped_y = rasterio.transform.xy(
            grid["transform"], outlet_row, outlet_col, offset="center"
        )
        features.append({
            "type": "Feature",
            "properties": {
                "candidate_id": candidate_id,
                "road_ids": metric["osm_road_ids"],
                "snap_distance_m": metric["candidate_to_outlet_snap_m"],
                "d8_direction_stable_all_four": metric["outlet_direction_stable_all_four"],
                "local_d8_stable_fraction": metric["d8_direction_stable_fraction_all_four"],
                "nearest_waterway_distance_m": metric["nearest_mapped_waterway_distance_m"],
                "nearest_waterbody_distance_m": metric["nearest_mapped_waterbody_distance_m"],
                "evidence_class": "terrain_screening",
            },
            "geometry": Point(snapped_x, snapped_y),
        })

    OUTPUT.mkdir(parents=True)
    fieldnames = list(rows[0])
    with (OUTPUT / "p1_outlet_sensitivity.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    gpd.GeoDataFrame(features, geometry="geometry", crs=EXPECTED_CRS).to_crs("EPSG:4326").to_file(
        OUTPUT / "p1_outlet_sensitivity.geojson", driver="GeoJSON"
    )

    summary = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "study_area": "Bhayli, Vadodara, India",
        "priority_candidates": list(CANDIDATE_IDS),
        "method": "Compare D8 direction codes, contributing-area values, local conditioned elevation and fill-depth distributions in a 500 m radius window around each fixed outlet across the four existing conditioning scenarios.",
        "grid": {"crs": grid["crs"], "resolution_m": 30, "window_radius_m": WINDOW_RADIUS_M},
        "context_layers": {
            "mapped_waterways": str(WATERWAYS.relative_to(ROOT)),
            "mapped_waterbodies": str(WATERBODIES.relative_to(ROOT)),
            "waterway_feature_count": int(len(waterways)),
            "waterbody_feature_count": int(len(waterbodies)),
        },
        "candidate_results": {
            row["candidate_id"]: {
                "outlet_direction_stable_all_four": row["outlet_direction_stable_all_four"],
                "d8_direction_stable_fraction_all_four": row["d8_direction_stable_fraction_all_four"],
                "nearest_mapped_waterway_distance_m": row["nearest_mapped_waterway_distance_m"],
                "nearest_mapped_waterbody_distance_m": row["nearest_mapped_waterbody_distance_m"],
                "outlet_accumulation_ha_by_scenario": {
                    scenario: row[f"{scenario}_outlet_accumulation_ha"] for scenario in SCENARIOS
                },
            }
            for row in rows
        },
        "limitations": [
            "The fixed outlet is a snapped terrain/road-screening cell, not a surveyed drain or crossing.",
            "A 500 m window is a local diagnostic scale, not a catchment boundary.",
            "D8 direction-code agreement is not validation of real flow direction.",
            "A 30 m DEM cannot resolve roadside drainage, culverts, kerbs, road crowns or small embankments.",
            "Mapped waterways and waterbodies are incomplete OSM context, not a municipal drainage inventory.",
            "No runoff, discharge, hydraulic capacity, flood depth, road overtopping or return-period probability is calculated.",
            "The audit is a diagnostic of model sensitivity, not a reason to choose one fill-depth scenario as truth.",
        ],
        "outputs": ["p1_outlet_sensitivity.csv", "p1_outlet_sensitivity.geojson"],
    }
    (OUTPUT / "sensitivity_audit_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
