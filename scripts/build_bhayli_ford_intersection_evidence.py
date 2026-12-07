from pathlib import Path
import json
import pandas as pd
import geopandas as gpd
from shapely.ops import unary_union

base = Path("data/processed/bhayli/engineering")
roads_path = Path("data/processed/bhayli/transport_network/bhayli_roads.geojson")
features_path = base / "remote_osm_local_audit_v1/p1_feature_associations.geojson"

out = base / "ford_intersection_evidence_v1"
if out.exists():
    raise FileExistsError(f"{out} already exists. Nothing overwritten.")
out.mkdir(parents=True)

targets = {
    "BHY-30M-C6941365ED": "way:371443349",
    "BHY-30M-37070D13C7": "way:927080317",
}
ford_id = "way:929704234"

roads = gpd.read_file(roads_path)
features = gpd.read_file(features_path)

if roads.crs is None or features.crs is None:
    raise RuntimeError("Missing CRS.")

roads = roads.to_crs("EPSG:32643")
features = features.to_crs("EPSG:32643")

# Deduplicate repeated candidate-feature association records.
ford_rows = features[features["feature_id"].astype(str) == ford_id]
if ford_rows.empty:
    raise RuntimeError(f"Ford {ford_id} not found in association GeoJSON.")

ford_geom = unary_union(list(ford_rows.geometry.dropna()))

# Candidate road IDs are stored as numeric OSM way IDs in the road file.
road_features = []
summary = []

for candidate_id, road_id in targets.items():
    numeric_id = road_id.split(":")[-1]
    selected = roads[roads["id"].astype(str) == numeric_id]

    if selected.empty:
        print("WARNING: no road fragments found for", road_id)
        continue

    road_geom = unary_union(list(selected.geometry.dropna()))
    intersection = road_geom.intersection(ford_geom)
    distance = road_geom.distance(ford_geom)

    print("\n", candidate_id)
    print("Road:", road_id, "| fragments:", len(selected))
    print("Ford:", ford_id)
    print("Minimum distance (m):", round(distance, 3))
    print("Intersects:", not intersection.is_empty)
    print("Intersection geometry:", intersection.geom_type)
    print("Intersection length (m):", round(intersection.length, 3))

    summary.append({
        "candidate_id": candidate_id,
        "candidate_road_id": road_id,
        "ford_id": ford_id,
        "road_fragment_count": len(selected),
        "road_to_ford_distance_m": distance,
        "intersects": not intersection.is_empty,
        "intersection_geometry_type": intersection.geom_type,
        "intersection_length_m": intersection.length,
        "interpretation": (
            "Geometric intersection with OSM-mapped ford; "
            "hydraulic function and flood exposure unverified"
            if not intersection.is_empty
            else "No geometric intersection with this mapped ford"
        )
    })

    road_features.append({
        "candidate_id": candidate_id,
        "osm_id": road_id,
        "feature_role": "candidate_road",
        "geometry": road_geom
    })

    road_features.append({
        "candidate_id": candidate_id,
        "osm_id": ford_id,
        "feature_role": "mapped_ford",
        "geometry": ford_geom
    })

    if not intersection.is_empty:
        road_features.append({
            "candidate_id": candidate_id,
            "osm_id": f"{road_id}__INTERSECTION__{ford_id}",
            "feature_role": "geometric_intersection",
            "geometry": intersection
        })

if not summary:
    raise RuntimeError("No candidate road geometries were found.")

pd.DataFrame(summary).to_csv(out / "ford_intersection_summary.csv", index=False)

evidence = gpd.GeoDataFrame(
    road_features,
    geometry="geometry",
    crs="EPSG:32643"
).to_crs("EPSG:4326")

evidence.to_file(
    out / "ford_intersection_evidence.geojson",
    driver="GeoJSON"
)

metadata = {
    "method": "Unary union of road fragments and deduplicated ford geometry",
    "metric_crs": "EPSG:32643",
    "road_source": str(roads_path),
    "ford_source": str(features_path),
    "ford_osm_id": ford_id,
    "limitations": [
        "OSM geometry and tags are mapped evidence, not field verification.",
        "Geometric intersection does not prove hydraulic connectivity.",
        "No flood depth, discharge, structure dimensions or condition are established.",
        "Candidate road geometry may contain fragmented OSM records."
    ]
}
(out / "evidence_metadata.json").write_text(
    json.dumps(metadata, indent=2),
    encoding="utf-8"
)

print("\nEvidence saved to:", out)
print("Files:")
for p in sorted(out.iterdir()):
    print(" -", p.name)
