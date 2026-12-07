from pathlib import Path
from datetime import datetime, timezone
import csv
import hashlib
import json

import geopandas as gpd
import pandas as pd
from pyrosm import OSM
from shapely.geometry import Point

ROOT = Path.cwd()
PBF = ROOT / "data/raw/osm_extracts/western-zone-latest.osm.pbf"
CANDIDATES = ROOT / "data/processed/bhayli/engineering/candidate_site_prioritisation_v1/candidate_sites_30m.csv"
OUT = ROOT / "data/processed/bhayli/engineering/remote_osm_local_audit_v1"

RADIUS_M = 250
CRS_METRIC = "EPSG:32643"
BBOX = [73.05, 22.25, 73.18, 22.34]

if not PBF.exists() or not CANDIDATES.exists():
    raise FileNotFoundError("Required PBF or candidate CSV is missing.")
if OUT.exists():
    raise FileExistsError(f"{OUT} already exists. Nothing overwritten.")

def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def get_tags(value):
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            result = json.loads(value)
            return result if isinstance(result, dict) else {}
        except Exception:
            return {}
    return {}

def merge_feature_tags(row):
    # Pyrosm may expose OSM tags as individual columns rather than
    # storing all of them in the "tags" field.
    tags = get_tags(row.get("tags"))

    tag_columns = [
        "waterway", "natural", "water", "landuse", "man_made",
        "tunnel", "culvert", "ford", "bridge", "highway",
        "railway", "layer", "name", "access"
    ]

    for key in tag_columns:
        value = row.get(key)
        if value is None:
            continue
        try:
            if pd.isna(value):
                continue
        except (TypeError, ValueError):
            pass

        value = str(value).strip()
        if value and value.lower() not in ("nan", "none"):
            tags.setdefault(key, value)

    return tags


def classify(tags):
    if tags.get("waterway"):
        return "waterway"

    if tags.get("natural") in ("water", "wetland") or tags.get("water"):
        return "waterbody"

    if tags.get("landuse") in ("basin", "reservoir"):
        return "basin"

    if tags.get("man_made") in ("drain", "ditch"):
        return "mapped_drain"

    if (
        tags.get("tunnel") == "culvert"
        or tags.get("culvert") not in (None, "", "no", "false")
    ):
        return "culvert"

    if tags.get("ford") not in (None, "", "no", "false"):
        return "ford"

    if tags.get("bridge") not in (None, "", "no", "false"):
        return "bridge"

    return None

print("Loading P1 candidates...")
df = pd.read_csv(CANDIDATES)
df = df[df["priority_tier"] == "P1"].copy()

if df.empty:
    raise RuntimeError("No P1 candidates found.")

candidate_gdf = gpd.GeoDataFrame(
    df,
    geometry=gpd.points_from_xy(df.longitude, df.latitude),
    crs="EPSG:4326"
).to_crs(CRS_METRIC)

print(f"P1 candidates: {len(candidate_gdf)}")
print("Opening local western-zone PBF...")

osm = OSM(str(PBF), bounding_box=BBOX)

print("Extracting candidate drainage/structure features...")
features = osm.get_data_by_custom_criteria(
    custom_filter={
        "waterway": True,
        "natural": ["water", "wetland"],
        "water": True,
        "landuse": ["basin", "reservoir"],
        "man_made": ["drain"],
        "tunnel": ["culvert"],
        "culvert": True,
        "bridge": True,
        "ford": True
    },
    filter_type="keep",
    keep_nodes=False,
    keep_ways=True,
    keep_relations=True
)

if features is None or features.empty:
    raise RuntimeError("No features returned by Pyrosm.")

if features.crs is None:
    raise RuntimeError("OSM feature CRS is missing; refusing to calculate distances.")

features = features.copy()

print("Available tag columns:")
print([
    c for c in [
        "waterway", "natural", "water", "landuse", "man_made",
        "tunnel", "culvert", "ford", "bridge", "highway", "railway"
    ] if c in features.columns
])

features["tags_dict"] = features.apply(merge_feature_tags, axis=1)
features["feature_class"] = features["tags_dict"].apply(classify)

print("Feature-class counts before spatial matching:")
print(features["feature_class"].value_counts(dropna=False).to_string())

features = features[features["feature_class"].notna()].copy()

print(f"Features after exact tag filtering: {len(features)}")

if features.empty:
    raise RuntimeError("No relevant tagged features found after filtering.")

features["feature_id"] = (
    features["osm_type"].astype(str) + ":" + features["id"].astype(str)
)

features = features.to_crs(CRS_METRIC)

records = []
geo_records = []

for _, candidate in candidate_gdf.iterrows():
    point = candidate.geometry
    matches = []

    for _, feature in features.iterrows():
        geom = feature.geometry
        if geom is None or geom.is_empty:
            continue

        distance = float(point.distance(geom))

        if distance <= RADIUS_M:
            tags = feature["tags_dict"]
            record = {
                "candidate_id": candidate["candidate_id"],
                "screening_order": candidate.get("screening_order", ""),
                "priority_tier": candidate["priority_tier"],
                "feature_id": feature["feature_id"],
                "feature_class": feature["feature_class"],
                "distance_to_geometry_m": round(distance, 2),
                "osm_name": tags.get("name", ""),
                "waterway": tags.get("waterway", ""),
                "natural": tags.get("natural", ""),
                "water": tags.get("water", ""),
                "landuse": tags.get("landuse", ""),
                "man_made": tags.get("man_made", ""),
                "tunnel": tags.get("tunnel", ""),
                "culvert": tags.get("culvert", ""),
                "bridge": tags.get("bridge", ""),
                "ford": tags.get("ford", ""),
                "highway": tags.get("highway", ""),
                "layer": tags.get("layer", ""),
                "all_tags_json": json.dumps(tags, ensure_ascii=False, sort_keys=True)
            }
            matches.append(record)

            geo_records.append({
                **record,
                "geometry": feature.geometry
            })

    records.extend(matches)

OUT.mkdir(parents=True)

fields = [
    "candidate_id", "screening_order", "priority_tier",
    "feature_id", "feature_class", "distance_to_geometry_m",
    "osm_name", "waterway", "natural", "water", "landuse",
    "man_made", "tunnel", "culvert", "bridge", "ford",
    "highway", "layer", "all_tags_json"
]

association_path = OUT / "p1_feature_associations.csv"
with association_path.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(sorted(
        records,
        key=lambda r: (int(r["screening_order"]), r["distance_to_geometry_m"])
    ))

if geo_records:
    geo = gpd.GeoDataFrame(
        geo_records,
        geometry="geometry",
        crs=CRS_METRIC
    ).to_crs("EPSG:4326")
    geo.to_file(OUT / "p1_feature_associations.geojson", driver="GeoJSON")

summary = []
for _, candidate in candidate_gdf.iterrows():
    matches = [r for r in records if r["candidate_id"] == candidate["candidate_id"]]
    counts = {}
    for match in matches:
        counts[match["feature_class"]] = counts.get(match["feature_class"], 0) + 1

    summary.append({
        "candidate_id": candidate["candidate_id"],
        "screening_order": candidate.get("screening_order", ""),
        "radius_m": RADIUS_M,
        "unique_features": len(set(r["feature_id"] for r in matches)),
        "waterways": counts.get("waterway", 0),
        "waterbodies": counts.get("waterbody", 0),
        "basins": counts.get("basin", 0),
        "mapped_drains": counts.get("mapped_drain", 0),
        "culverts": counts.get("culvert", 0),
        "bridges": counts.get("bridge", 0),
        "fords": counts.get("ford", 0),
        "nearest_feature_distance_m": (
            min(r["distance_to_geometry_m"] for r in matches)
            if matches else None
        ),
        "interpretation": "OSM mapping evidence only; not field verified"
    })

summary_path = OUT / "p1_remote_osm_summary.csv"
pd.DataFrame(summary).to_csv(summary_path, index=False)

metadata = {
    "run_utc": datetime.now(timezone.utc).isoformat(),
    "source_pbf": str(PBF),
    "source_pbf_bytes": PBF.stat().st_size,
    "source_pbf_sha256": sha256(PBF),
    "candidate_csv_sha256": sha256(CANDIDATES),
    "bounding_box_wgs84": BBOX,
    "candidate_count": len(candidate_gdf),
    "extracted_feature_count_before_exact_filter": int(len(osm.get_data_by_custom_criteria(
        custom_filter={"waterway": True},
        filter_type="keep",
        keep_nodes=False,
        keep_ways=True,
        keep_relations=True
    ))) if False else None,
    "relevant_feature_count_after_filter": int(len(features)),
    "association_count": len(records),
    "search_radius_m": RADIUS_M,
    "distance_method": "Point-to-full-feature-geometry distance in EPSG:32643",
    "limitations": [
        "OSM completeness varies; absence of a feature is not proof of physical absence.",
        "Mapped culverts, bridges and fords are not automatically stormwater structures.",
        "No dimensions, invert elevations, flow capacity or condition are known.",
        "PBF extract date and completeness must be checked separately.",
        "This is remote screening, not field verification or final engineering design."
    ]
}
(OUT / "audit_metadata.json").write_text(
    json.dumps(metadata, indent=2, ensure_ascii=False),
    encoding="utf-8"
)

print("\nLOCAL SPATIAL AUDIT COMPLETE")
print("Output folder:", OUT)
print("Relevant mapped features:", len(features))
print("Candidate-feature associations:", len(records))

print("\nP1 CANDIDATE SUMMARY")
print(pd.DataFrame(summary).to_string(index=False))

print("\nCLOSEST FEATURE ASSOCIATIONS")
if records:
    print(pd.DataFrame(records).sort_values(
        ["screening_order", "distance_to_geometry_m"]
    )[[
        "candidate_id", "feature_id", "feature_class",
        "distance_to_geometry_m", "osm_name", "tunnel",
        "culvert", "bridge", "waterway"
    ]].to_string(index=False))
else:
    print("No relevant mapped features within 250 m of any P1 candidate.")

print("\nNo original candidate, DEM or hydrology files were modified.")
