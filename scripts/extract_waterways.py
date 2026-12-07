import argparse
from pathlib import Path
import json
import hashlib
from datetime import datetime, timezone

import geopandas as gpd
import pandas as pd
from pyrosm import OSM


ROOT = Path(__file__).resolve().parents[1]

STUDIES = [
    {
        "id": "savar",
        "name": "Savar, Bangladesh",
        "pbf": ROOT / "data/raw/osm_extracts/bangladesh-latest.osm.pbf",
        "boundary": ROOT / "data/boundaries/savar_study_area.geojson",
        "metric_crs": "EPSG:32646",
    },
    {
        "id": "bhayli",
        "name": "Bhayli, Vadodara, India",
        "pbf": ROOT / "data/raw/osm_extracts/western-zone-latest.osm.pbf",
        "boundary": ROOT / "data/boundaries/bhayli_study_area.geojson",
        "metric_crs": "EPSG:32643",
    },
]

WATERWAY_VALUES = {
    "river", "stream", "canal", "drain", "ditch",
    "tidal_channel", "fairway",
    "pressurised", "wadi", "brook", "culvert",
    "riverbank", "dock", "dam",
}

WATERBODY_NATURAL = {
    "water", "wetland", "bay", "strait",
}

WATERBODY_LANDUSE = {
    "reservoir", "basin",
}

WATER_VALUES = {
    "lake", "pond", "reservoir", "basin", "lagoon",
    "oxbow", "river", "canal", "pond",
}


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def clean_frame(frame):
    if frame is None or frame.empty:
        return gpd.GeoDataFrame(
            geometry=[],
            crs="EPSG:4326",
        )

    frame = frame.copy()

    if frame.crs is None:
        frame = frame.set_crs("EPSG:4326")

    frame = frame.to_crs("EPSG:4326")
    frame = frame[frame.geometry.notna()].copy()
    frame = frame[~frame.geometry.is_empty].copy()

    # Remove duplicate OSM objects where the same object
    # appears more than once in the returned data.
    identity = [
        column for column in ["osm_type", "id", "version"]
        if column in frame.columns
    ]

    if "id" in frame.columns:
        frame = frame.drop_duplicates(
            subset=identity if identity else ["id"]
        )

    return frame


def intersect_boundary(frame, boundary):
    if frame.empty:
        return frame.copy()

    clipped = gpd.clip(frame, boundary)
    clipped = clipped[clipped.geometry.notna()].copy()
    clipped = clipped[~clipped.geometry.is_empty].copy()
    return clipped


def tag_values(frame, column, allowed):
    if frame.empty or column not in frame.columns:
        return frame.iloc[0:0].copy()

    values = frame[column].astype("string").str.lower()
    return frame[values.isin(allowed)].copy()



DRAINAGE_WATERWAY_VALUES = {"drain", "ditch"}
POSITIVE_TAG_VALUES = {"yes", "true", "1", "culvert", "pipe", "box", "arch"}
WATER_PIPE_SUBSTANCES = {"water", "stormwater", "rainwater"}


def _tag_text(value):
    if value is None or pd.isna(value):
        return ""
    return str(value).strip().lower()


def classify_drainage_candidates(frame):
    """Select explicitly tagged drainage-related OSM objects only."""
    if frame.empty:
        result = frame.copy()
        result["drainage_candidate_type"] = pd.Series(dtype="string")
        result["drainage_evidence_tags"] = pd.Series(dtype="string")
        return result
    selected = []
    candidate_types = []
    evidence_tags = []
    for _, row in frame.iterrows():
        waterway = _tag_text(row.get("waterway"))
        culvert = _tag_text(row.get("culvert"))
        tunnel = _tag_text(row.get("tunnel"))
        man_made = _tag_text(row.get("man_made"))
        substance = _tag_text(row.get("substance"))
        covered = _tag_text(row.get("covered"))
        tags = []
        candidate_type = None
        if waterway in DRAINAGE_WATERWAY_VALUES:
            candidate_type = "mapped_open_drain_or_ditch"
            tags.append(f"waterway={waterway}")
        elif culvert in POSITIVE_TAG_VALUES:
            candidate_type = "mapped_culvert_tag"
            tags.append(f"culvert={culvert}")
        elif tunnel == "culvert":
            candidate_type = "mapped_culvert_tunnel"
            tags.append("tunnel=culvert")
        elif man_made == "pipeline" and substance in WATER_PIPE_SUBSTANCES:
            candidate_type = "mapped_water_or_stormwater_pipeline"
            tags.extend(["man_made=pipeline", f"substance={substance}"])
        if candidate_type:
            if covered in POSITIVE_TAG_VALUES:
                tags.append(f"covered={covered}")
            selected.append(row)
            candidate_types.append(candidate_type)
            evidence_tags.append(";".join(tags))
    if not selected:
        result = frame.iloc[0:0].copy()
        result["drainage_candidate_type"] = pd.Series(dtype="string")
        result["drainage_evidence_tags"] = pd.Series(dtype="string")
        return result
    result = gpd.GeoDataFrame(selected, geometry=frame.geometry.name, crs=frame.crs)
    result["drainage_candidate_type"] = candidate_types
    result["drainage_evidence_tags"] = evidence_tags
    identity = [c for c in ["osm_type", "id", "version"] if c in result.columns]
    if identity:
        result = result.drop_duplicates(subset=identity)
    return result


def main(study_filter=None):
    selected_studies = [
        study for study in STUDIES
        if study_filter in (None, "both") or study["id"] == study_filter
    ]
    if not selected_studies:
        raise ValueError(f"Unknown study filter: {study_filter}")

    for study in selected_studies:
        print("\n" + "=" * 65)
        print("PROCESSING:", study["name"])
        print("=" * 65)

        pbf = study["pbf"]
        boundary_path = study["boundary"]
        output_dir = (
            ROOT / "data" / "processed" /
            study["id"] / "hydrology"
        )
        output_dir.mkdir(parents=True, exist_ok=True)

        if not pbf.is_file():
            raise FileNotFoundError(f"Missing PBF: {pbf}")

        if not boundary_path.is_file():
            raise FileNotFoundError(
                f"Missing study boundary: {boundary_path}"
            )

        boundary_gdf = gpd.read_file(boundary_path)

        if boundary_gdf.crs is None:
            raise ValueError(
                f"Boundary has no CRS: {boundary_path}"
            )

        boundary_gdf = boundary_gdf.to_crs("EPSG:4326")
        boundary_geom = boundary_gdf.geometry.union_all()

        if boundary_geom.is_empty or not boundary_geom.is_valid:
            raise ValueError(
                f"Boundary is empty or invalid: {boundary_path}"
            )

        # Load a 500 m surrounding buffer from the regional PBF.
        boundary_metric = gpd.GeoSeries(
            [boundary_geom], crs="EPSG:4326"
        ).to_crs(study["metric_crs"])

        buffered_metric = boundary_metric.buffer(500)
        buffered_wgs84 = buffered_metric.to_crs("EPSG:4326")
        bbox = tuple(buffered_wgs84.total_bounds)

        print("PBF:", pbf.name)
        print("Boundary:", boundary_path.name)
        print("Metric CRS:", study["metric_crs"])
        print("Loading regional extract around study area...")

        osm = OSM(
            str(pbf),
            bounding_box=bbox,
            keep_node_info=True,
        )

        print("Extracting water-related OSM features...")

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

        print("Raw water-related features:", len(raw))

        if raw.empty:
            print("No matching OSM features returned.")
            waterways = raw.copy()
            waterbodies = raw.copy()
            drainage_assets = classify_drainage_candidates(raw)
        else:
            # Retain only relevant tagged objects.
            waterway_features = tag_values(
                raw, "waterway", WATERWAY_VALUES
            )

            natural_water = tag_values(
                raw, "natural", WATERBODY_NATURAL
            )

            landuse_water = tag_values(
                raw, "landuse", WATERBODY_LANDUSE
            )

            water_tagged = tag_values(
                raw, "water", WATER_VALUES
            )

            waterbody_features = pd.concat(
                [natural_water, landuse_water, water_tagged],
                ignore_index=True,
            )

            waterbody_features = gpd.GeoDataFrame(
                waterbody_features,
                geometry="geometry",
                crs="EPSG:4326",
            )

            # Deduplicate waterbody objects.
            identity = [
                c for c in ["osm_type", "id", "version"]
                if c in waterbody_features.columns
            ]
            if identity:
                waterbody_features = (
                    waterbody_features.drop_duplicates(
                        subset=identity
                    )
                )

            waterways = waterway_features[
                waterway_features.geometry.geom_type.isin(
                    ["LineString", "MultiLineString"]
                )
            ].copy()

            # Riverbanks and other polygon waterways are water bodies.
            polygon_waterways = waterway_features[
                waterway_features.geometry.geom_type.isin(
                    ["Polygon", "MultiPolygon"]
                )
            ].copy()

            waterbodies = pd.concat(
                [waterbody_features, polygon_waterways],
                ignore_index=True,
            )

            drainage_assets = classify_drainage_candidates(raw)

            waterbodies = gpd.GeoDataFrame(
                waterbodies,
                geometry="geometry",
                crs="EPSG:4326",
            )

        print("Clipping features to approved study boundary...")

        boundary_frame = gpd.GeoDataFrame(
            geometry=[boundary_geom],
            crs="EPSG:4326",
        )

        waterways = intersect_boundary(
            waterways, boundary_frame
        )
        waterbodies = intersect_boundary(
            waterbodies, boundary_frame
        )
        drainage_assets = intersect_boundary(
            drainage_assets, boundary_frame
        )

        # Calculate clipped geometry lengths in the local metric CRS.
        if not waterways.empty:
            metric_lines = waterways.to_crs(
                study["metric_crs"]
            )
            waterways["length_km"] = (
                metric_lines.geometry.length / 1000
            ).round(6)

        if not waterbodies.empty:
            metric_polygons = waterbodies.to_crs(
                study["metric_crs"]
            )
            waterbodies["area_ha"] = (
                metric_polygons.geometry.area / 10000
            ).round(6)

        waterways_path = output_dir / "waterways.geojson"
        waterbodies_path = output_dir / "waterbodies.geojson"
        drainage_assets_path = output_dir / "drainage_assets.geojson"

        waterways.to_file(
            waterways_path,
            driver="GeoJSON",
        )
        waterbodies.to_file(
            waterbodies_path,
            driver="GeoJSON",
        )
        drainage_assets.to_file(
            drainage_assets_path,
            driver="GeoJSON",
        )

        # Summarise the mapped OSM classifications.
        def counts(frame, column):
            if frame.empty or column not in frame.columns:
                return {}
            return {
                str(key): int(value)
                for key, value in
                frame[column].fillna("untagged")
                .value_counts().items()
            }

        summary = {
            "study_id": study["id"],
            "study_name": study["name"],
            "boundary_file": str(boundary_path.relative_to(ROOT)),
            "boundary_status": (
                "User-approved candidate study polygon; "
                "not an official administrative boundary"
            ),
            "source": "OpenStreetMap contributors",
            "source_distribution": "Geofabrik regional PBF extract",
            "source_file": pbf.name,
            "source_sha256": sha256_file(pbf),
            "source_license": "Open Database License (ODbL) 1.0",
            "attribution": "© OpenStreetMap contributors",
            "retrieved_or_processed_utc": datetime.now(
                timezone.utc
            ).isoformat(),
            "metric_crs": study["metric_crs"],
            "buffer_used_for_pbf_loading_m": 500,
            "raw_hydrology_feature_count": int(len(raw)),
            "clipped_waterway_feature_count": int(len(waterways)),
            "clipped_waterbody_feature_count": int(len(waterbodies)),
            "clipped_drainage_candidate_count": int(len(drainage_assets)),
            "drainage_candidate_types": (
                {str(key): int(value) for key, value in
                 drainage_assets["drainage_candidate_type"].value_counts().items()}
                if "drainage_candidate_type" in drainage_assets.columns else {}
            ),
            "waterway_tags": counts(waterways, "waterway"),
            "waterbody_natural_tags": counts(waterbodies, "natural"),
            "waterbody_landuse_tags": counts(waterbodies, "landuse"),
            "waterbody_water_tags": counts(waterbodies, "water"),
            "total_clipped_waterway_length_km": (
                round(float(waterways["length_km"].sum()), 4)
                if "length_km" in waterways.columns else 0
            ),
            "limitations": [
                "OSM features are volunteered mapped records and may be incomplete.",
                "Absence of a mapped drain does not establish absence of a physical drain.",
                "The drainage_assets layer contains only explicitly tagged OSM drains, ditches, culverts, or water/stormwater pipelines.",
                "Mapped drainage candidates are not field-verified and have no verified dimensions, invert, capacity, condition, connectivity, or ownership.",
                "This extraction is not a complete stormwater drainage inventory; missing OSM objects do not establish missing physical assets.",
                "Mapped water features are not observed flood extents or flood depths.",
                "Features are clipped to the approved candidate study polygon.",
                "Point-only water features are not included in the line and polygon outputs.",
            ],
            "outputs": {
                "waterways": str(waterways_path.relative_to(ROOT)),
                "waterbodies": str(waterbodies_path.relative_to(ROOT)),
                "drainage_assets": str(drainage_assets_path.relative_to(ROOT)),
            },
        }

        summary_path = output_dir / "hydrology_summary.json"
        summary_path.write_text(
            json.dumps(summary, indent=2),
            encoding="utf-8",
        )

        csv_rows = []

        for tag, values in summary["waterway_tags"].items():
            csv_rows.append({
                "dataset": "waterways",
                "tag": "waterway",
                "value": tag,
                "feature_count": values,
            })

        for column in [
            "waterbody_natural_tags",
            "waterbody_landuse_tags",
            "waterbody_water_tags",
        ]:
            tag_name = column.replace("waterbody_", "")
            for tag, count in summary[column].items():
                csv_rows.append({
                    "dataset": "waterbodies",
                    "tag": tag_name,
                    "value": tag,
                    "feature_count": count,
                })

        pd.DataFrame(
            csv_rows,
            columns=[
                "dataset", "tag", "value", "feature_count"
            ],
        ).to_csv(
            output_dir / "hydrology_summary.csv",
            index=False,
        )

        print("\nRESULTS")
        print("Waterway features:", len(waterways))
        print("Waterbody features:", len(waterbodies))
        print("Mapped drainage candidates:", len(drainage_assets))
        print(
            "Clipped waterway length:",
            summary["total_clipped_waterway_length_km"],
            "km",
        )
        print("Waterway classifications:", summary["waterway_tags"])
        print("Waterbody natural tags:", summary["waterbody_natural_tags"])
        print("Waterbody landuse tags:", summary["waterbody_landuse_tags"])
        print("Waterbody water tags:", summary["waterbody_water_tags"])
        print("Saved to:", output_dir)

    print("\nSelected hydrology extraction completed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Extract mapped waterways, waterbodies and drainage candidates."
    )
    parser.add_argument(
        "--study",
        choices=["savar", "bhayli", "both"],
        default="both",
        help="Study area to process (default: both).",
    )
    args = parser.parse_args()
    main(args.study)
