from pathlib import Path
import geopandas as gpd
import pandas as pd

base = Path("data/processed/bhayli/engineering")
roads_path = Path("data/processed/bhayli/transport_network/bhayli_roads.geojson")
features_path = base / "remote_osm_local_audit_v1/p1_feature_associations.geojson"

out = base / "road_feature_geometry_check_v1"
if out.exists():
    raise FileExistsError(f"{out} already exists. Nothing overwritten.")
out.mkdir(parents=True)

targets = {
    "BHY-30M-C6941365ED": "way:371443349",
    "BHY-30M-37070D13C7": "way:927080317",
}

print("Loading road network...")
roads = gpd.read_file(roads_path)
print("Road columns:", list(roads.columns))
print("Road features:", len(roads))

print("\nLoading nearby OSM features...")
features = gpd.read_file(features_path)
print("Feature columns:", list(features.columns))
print("Feature records:", len(features))

if roads.crs is None or features.crs is None:
    raise RuntimeError("Missing CRS. Cannot safely calculate distances.")

metric_crs = "EPSG:32643"
roads = roads.to_crs(metric_crs)
features = features.to_crs(metric_crs)

# Locate road records by searching all non-geometry attributes.
road_id_column = None
for col in roads.columns:
    if col == roads.geometry.name:
        continue
    values = roads[col].astype(str)
    if any(values.str.contains(r"371443349|927080317", regex=True, na=False)):
        road_id_column = col
        break

if road_id_column is None:
    raise RuntimeError(
        "Could not locate candidate OSM IDs in road attributes. "
        "Inspect the printed road columns."
    )

print("\nRoad ID column detected:", road_id_column)

results = []

for candidate_id, target_road_id in targets.items():
    selected = roads[
        roads[road_id_column].astype(str).str.contains(
            target_road_id.split(":")[-1], regex=False, na=False
        )
    ]

    print("\n" + "=" * 80)
    print("CANDIDATE:", candidate_id)
    print("TARGET ROAD:", target_road_id)
    print("Matching road records:", len(selected))

    if selected.empty:
        continue

    for road_idx, road in selected.iterrows():
        geom = road.geometry
        print("Road geometry:", geom.geom_type, "| length:", round(geom.length, 2), "m")

        for _, feature in features.iterrows():
            feature_geom = feature.geometry
            if geom is None or feature_geom is None:
                continue

            distance = geom.distance(feature_geom)
            intersects = geom.intersects(feature_geom)

            record = {
                "candidate_id": candidate_id,
                "candidate_road_id": target_road_id,
                "feature_id": feature.get("feature_id"),
                "feature_class": feature.get("feature_class"),
                "feature_distance_to_road_m": distance,
                "geometries_intersect": intersects,
                "road_geometry_type": geom.geom_type,
                "feature_geometry_type": feature_geom.geom_type,
            }
            results.append(record)

result_df = pd.DataFrame(results)

if not result_df.empty:
    result_df = result_df.sort_values(
        ["candidate_id", "feature_distance_to_road_m"]
    )
    result_df.to_csv(
        out / "road_to_feature_geometry_distances.csv", index=False
    )

    for cid in targets:
        subset = result_df[result_df.candidate_id == cid]
        print("\nNEAREST FEATURES —", cid)
        print(subset.head(10).to_string(index=False))

    print("\nSaved:", out / "road_to_feature_geometry_distances.csv")
else:
    print("\nNo geometry comparisons could be completed.")

print("\nGeometry comparison complete.")
