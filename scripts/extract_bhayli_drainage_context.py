from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
from pyrosm import OSM

from extract_waterways import (
    WATERBODY_LANDUSE,
    WATERBODY_NATURAL,
    WATER_VALUES,
    WATERWAY_VALUES,
    classify_drainage_candidates,
    clean_frame,
    tag_values,
)

ROOT = Path(__file__).resolve().parents[1]
PBF = ROOT / "data/raw/osm_extracts/western-zone-latest.osm.pbf"
BOUNDARY = ROOT / "data/boundaries/bhayli_study_area.geojson"
CANDIDATES = (
    ROOT
    / "data/processed/bhayli/engineering/"
    / "candidate_site_prioritisation_v1/candidate_sites_30m.geojson"
)
OUTPUT = ROOT / "data/processed/bhayli/engineering/drainage_context_2km_v1"
METRIC_CRS = "EPSG:32643"
P1_IDS = (
    "BHY-30M-C29FA48608",
    "BHY-30M-C6941365ED",
    "BHY-30M-37070D13C7",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def retain_intersecting_context(
    frame: gpd.GeoDataFrame, search_area: Any
) -> gpd.GeoDataFrame:
    """Keep complete OSM geometries intersecting the search buffer; do not clip."""
    if frame.empty:
        return frame.copy().reset_index(drop=True)
    result = frame.loc[
        frame.geometry.notna()
        & ~frame.geometry.is_empty
        & frame.geometry.intersects(search_area)
    ].copy()
    return result.reset_index(drop=True)


def _osm_ref(row: pd.Series) -> str:
    osm_type_value = row.get("osm_type")
    osm_type = str(osm_type_value) if pd.notna(osm_type_value) else "unknown"
    osm_id = row.get("id")
    return f"{osm_type}:{osm_id}" if pd.notna(osm_id) else ""


def _nearest_record(
    source: gpd.GeoDataFrame, point: Any
) -> tuple[pd.Series | None, float | None]:
    if source.empty:
        return None, None
    distances = source.geometry.distance(point)
    index = distances.idxmin()
    return source.loc[index], float(distances.loc[index])


def build_candidate_proximity(
    candidates: gpd.GeoDataFrame,
    drainage: gpd.GeoDataFrame,
    waterways: gpd.GeoDataFrame,
    waterbodies: gpd.GeoDataFrame,
) -> pd.DataFrame:
    rows = []
    for _, candidate in candidates.iterrows():
        point = candidate.geometry
        nearest_drain, drain_distance = _nearest_record(drainage, point)
        nearest_waterway, waterway_distance = _nearest_record(waterways, point)
        nearest_waterbody, waterbody_distance = _nearest_record(waterbodies, point)
        rows.append(
            {
                "candidate_id": candidate["candidate_id"],
                "osm_road_ids": candidate.get("osm_road_ids", ""),
                "priority_tier": candidate.get("priority_tier", ""),
                "nearest_explicit_drainage_osm_ref": (
                    _osm_ref(nearest_drain) if nearest_drain is not None else ""
                ),
                "nearest_explicit_drainage_class": (
                    str(nearest_drain.get("drainage_candidate_type", ""))
                    if nearest_drain is not None
                    else ""
                ),
                "nearest_explicit_drainage_distance_m": drain_distance,
                "nearest_mapped_waterway_osm_ref": (
                    _osm_ref(nearest_waterway)
                    if nearest_waterway is not None
                    else ""
                ),
                "nearest_mapped_waterway_tag": (
                    str(nearest_waterway.get("waterway", ""))
                    if nearest_waterway is not None
                    else ""
                ),
                "nearest_mapped_waterway_distance_m": waterway_distance,
                "nearest_mapped_waterbody_osm_ref": (
                    _osm_ref(nearest_waterbody)
                    if nearest_waterbody is not None
                    else ""
                ),
                "nearest_mapped_waterbody_distance_m": waterbody_distance,
                "evidence_class": "osm_mapped_context_only",
                "field_verification_status": "NOT_SURVEYED",
                "hydraulic_connectivity_status": "UNKNOWN",
            }
        )
    return pd.DataFrame(rows)


def build_field_priority(
    drainage: gpd.GeoDataFrame, candidates: gpd.GeoDataFrame
) -> pd.DataFrame:
    rows = []
    for _, asset in drainage.iterrows():
        point = asset.geometry.representative_point()
        nearest_candidate, distance = _nearest_record(candidates, point)
        centroid = asset.geometry.centroid
        geographic = gpd.GeoSeries([centroid], crs=METRIC_CRS).to_crs("EPSG:4326")
        rows.append(
            {
                "osm_ref": _osm_ref(asset),
                "drainage_candidate_type": asset.get("drainage_candidate_type", ""),
                "drainage_evidence_tags": asset.get("drainage_evidence_tags", ""),
                "geometry_type": asset.geometry.geom_type,
                "geometry_centroid_lon": float(geographic.iloc[0].x),
                "geometry_centroid_lat": float(geographic.iloc[0].y),
                "nearest_p1_candidate_id": (
                    str(nearest_candidate["candidate_id"])
                    if nearest_candidate is not None
                    else ""
                ),
                "distance_to_nearest_p1_candidate_m": distance,
                "evidence_class": "osm_explicit_tag_candidate",
                "field_verification_status": "NOT_SURVEYED",
                "dimensions_status": "UNKNOWN",
                "invert_levels_status": "UNKNOWN",
                "condition_status": "UNKNOWN",
                "connectivity_status": "UNKNOWN",
                "capacity_status": "UNKNOWN",
            }
        )
    return pd.DataFrame(rows)


def extract_context(buffer_m: float = 2000.0) -> dict[str, Any]:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite existing output: {OUTPUT}")
    for path in (PBF, BOUNDARY, CANDIDATES):
        if not path.is_file():
            raise FileNotFoundError(path)

    boundary = gpd.read_file(BOUNDARY)
    if boundary.empty or boundary.crs is None:
        raise ValueError("Bhayli boundary is empty or has no CRS.")
    boundary_metric = boundary.to_crs(METRIC_CRS)
    search_geometry = boundary_metric.geometry.union_all().buffer(buffer_m)
    search_wgs84 = gpd.GeoSeries([search_geometry], crs=METRIC_CRS).to_crs(
        "EPSG:4326"
    )
    bbox = tuple(search_wgs84.total_bounds)

    osm = OSM(str(PBF), bounding_box=bbox, keep_node_info=True)
    raw = osm.get_data_by_custom_criteria(
        osm_keys_to_keep=[
            "waterway",
            "natural",
            "landuse",
            "water",
            "culvert",
            "tunnel",
            "man_made",
            "substance",
            "covered",
        ],
        keep_nodes=True,
        keep_ways=True,
        keep_relations=True,
        keep_other_tags=False,
    )
    raw = clean_frame(raw)
    if raw.empty:
        raise RuntimeError("No water-related OSM features were returned.")

    waterway_features = tag_values(raw, "waterway", WATERWAY_VALUES)
    waterways = waterway_features[
        waterway_features.geometry.geom_type.isin(
            ["LineString", "MultiLineString"]
        )
    ].copy()

    natural_water = tag_values(raw, "natural", WATERBODY_NATURAL)
    landuse_water = tag_values(raw, "landuse", WATERBODY_LANDUSE)
    water_tagged = tag_values(raw, "water", WATER_VALUES)
    waterbodies = gpd.GeoDataFrame(
        pd.concat(
            [natural_water, landuse_water, water_tagged],
            ignore_index=True,
        ),
        geometry="geometry",
        crs=raw.crs,
    )
    polygon_waterways = waterway_features[
        waterway_features.geometry.geom_type.isin(["Polygon", "MultiPolygon"])
    ].copy()
    waterbodies = gpd.GeoDataFrame(
        pd.concat([waterbodies, polygon_waterways], ignore_index=True),
        geometry="geometry",
        crs=raw.crs,
    ).drop_duplicates(
        subset=[
            column
            for column in ["osm_type", "id", "version"]
            if column in waterbodies.columns
        ]
    )
    drainage = classify_drainage_candidates(raw)

    waterways = retain_intersecting_context(
        waterways.to_crs(METRIC_CRS), search_geometry
    )
    waterbodies = retain_intersecting_context(
        waterbodies.to_crs(METRIC_CRS), search_geometry
    )
    drainage = retain_intersecting_context(
        drainage.to_crs(METRIC_CRS), search_geometry
    )

    candidate_frame = gpd.read_file(CANDIDATES)
    if candidate_frame.empty or candidate_frame.crs is None:
        raise ValueError("Candidate-site layer is empty or has no CRS.")
    candidate_frame = candidate_frame[
        candidate_frame["candidate_id"].isin(P1_IDS)
    ].to_crs(METRIC_CRS).reset_index(drop=True)
    if set(candidate_frame["candidate_id"]) != set(P1_IDS):
        raise ValueError("Candidate-site layer does not contain all three P1 IDs.")

    proximity = build_candidate_proximity(
        candidate_frame, drainage, waterways, waterbodies
    )
    field_priority = build_field_priority(drainage, candidate_frame)

    OUTPUT.mkdir(parents=True)
    waterways.to_crs("EPSG:4326").to_file(
        OUTPUT / "waterways_2km.geojson", driver="GeoJSON"
    )
    waterbodies.to_crs("EPSG:4326").to_file(
        OUTPUT / "waterbodies_2km.geojson", driver="GeoJSON"
    )
    drainage.to_crs("EPSG:4326").to_file(
        OUTPUT / "explicit_drainage_candidates_2km.geojson",
        driver="GeoJSON",
    )
    proximity.to_csv(OUTPUT / "p1_candidate_proximity.csv", index=False)
    field_priority.to_csv(
        OUTPUT / "drainage_field_investigation_priority.csv", index=False
    )

    summary = {
        "study_area": "Bhayli, Vadodara, India",
        "boundary_file": str(BOUNDARY.relative_to(ROOT)),
        "boundary_status": (
            "Project-defined candidate polygon; not an official administrative boundary"
        ),
        "source": "OpenStreetMap contributors via Geofabrik regional PBF",
        "source_file": str(PBF.relative_to(ROOT)),
        "source_sha256": sha256_file(PBF),
        "source_license": "Open Database License (ODbL) 1.0",
        "attribution": "© OpenStreetMap contributors",
        "processed_utc": datetime.now(timezone.utc).isoformat(),
        "metric_crs": METRIC_CRS,
        "context_buffer_m": buffer_m,
        "geometry_policy": (
            "Retain complete mapped geometries intersecting the buffered study area; "
            "do not clip features to the project boundary."
        ),
        "raw_water_related_feature_count": int(len(raw)),
        "mapped_waterway_line_count": int(len(waterways)),
        "mapped_waterbody_count": int(len(waterbodies)),
        "explicit_drainage_candidate_count": int(len(drainage)),
        "drainage_candidate_types": (
            {
                str(key): int(value)
                for key, value in drainage[
                    "drainage_candidate_type"
                ].value_counts().items()
            }
            if not drainage.empty
            else {}
        ),
        "p1_candidate_count": int(len(candidate_frame)),
        "field_verified_assets": 0,
        "field_verified_connectivity_links": 0,
        "limitations": [
            "OSM features are volunteered mapped records and may be incomplete or mis-tagged.",
            "No OSM feature is field-verified by this workflow.",
            "Distance to a P1 candidate is a screening metric, not hydraulic connectivity.",
            "No dimensions, invert levels, condition, ownership, capacity or operating status are inferred.",
            "Absence of a mapped drain does not establish absence of a physical drain.",
            "The project boundary is a candidate analytical extent, not an official municipal boundary.",
            "No rainfall, runoff, inundation depth, overtopping or passability is calculated.",
        ],
        "outputs": [
            "waterways_2km.geojson",
            "waterbodies_2km.geojson",
            "explicit_drainage_candidates_2km.geojson",
            "p1_candidate_proximity.csv",
            "drainage_field_investigation_priority.csv",
        ],
    }
    (OUTPUT / "drainage_context_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build a buffered Bhayli OSM drainage evidence register."
    )
    parser.add_argument("--buffer-m", type=float, default=2000.0)
    args = parser.parse_args()
    if not 500 <= args.buffer_m <= 10000:
        raise ValueError("--buffer-m must be between 500 and 10000.")
    print(json.dumps(extract_context(args.buffer_m), indent=2))


if __name__ == "__main__":
    main()
