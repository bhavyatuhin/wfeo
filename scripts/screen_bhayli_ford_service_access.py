from pathlib import Path
import json
import pandas as pd
import geopandas as gpd

base = Path("data/processed/bhayli/engineering")
evidence_path = base / "ford_intersection_evidence_v1/ford_intersection_evidence.geojson"
roads_path = Path("data/processed/bhayli/transport_network/bhayli_roads.geojson")
health_path = Path("data/processed/bhayli/essential_facilities/bhayli_healthcare_facilities.geojson")

out = base / "ford_service_access_screening_v1"
if out.exists():
    raise FileExistsError(f"{out} already exists. Nothing overwritten.")
out.mkdir(parents=True)

evidence = gpd.read_file(evidence_path)
roads = gpd.read_file(roads_path)
health = gpd.read_file(health_path)

for name, layer in [("evidence", evidence), ("roads", roads), ("healthcare", health)]:
    if layer.crs is None:
        raise RuntimeError(f"{name} layer has no CRS.")

metric = "EPSG:32643"
evidence_m = evidence.to_crs(metric)
roads_m = roads.to_crs(metric)
health_m = health.to_crs(metric)

intersection = evidence_m[
    evidence_m["feature_role"] == "geometric_intersection"
]

if intersection.empty:
    raise RuntimeError("No geometric intersection point found.")

# One point for the target candidate.
target = intersection[
    intersection["candidate_id"] == "BHY-30M-C6941365ED"
].copy()

if target.empty:
    raise RuntimeError("Target candidate intersection missing.")

point = target.geometry.iloc[0]
if point.geom_type != "Point":
    point = point.representative_point()

point_wgs = gpd.GeoSeries([point], crs=metric).to_crs("EPSG:4326").iloc[0]

print("\nFORD CROSSING LOCATION")
print("Latitude:", point_wgs.y)
print("Longitude:", point_wgs.x)

# Nearby road geometry within 100 m.
roads_m = roads_m.copy()
roads_m["distance_to_crossing_m"] = roads_m.geometry.distance(point)
nearby_roads = roads_m[roads_m["distance_to_crossing_m"] <= 100].copy()

# Deduplicate OSM way IDs for reporting.
road_id_col = "id" if "id" in nearby_roads.columns else None
if road_id_col:
    nearby_roads = nearby_roads.sort_values("distance_to_crossing_m")
    nearby_roads = nearby_roads.drop_duplicates(subset=[road_id_col])

road_cols = [
    c for c in [
        "id", "highway", "name", "surface", "bridge",
        "ford", "tunnel", "length", "distance_to_crossing_m"
    ] if c in nearby_roads.columns
]

print("\nUNIQUE NEARBY ROAD FEATURES WITHIN 100 M")
print("Count:", len(nearby_roads))
if not nearby_roads.empty:
    print(nearby_roads[road_cols].to_string(index=False))

# Nearest healthcare facilities: straight-line only.
health_m = health_m.copy()
health_m["straight_line_distance_m"] = health_m.geometry.distance(point)
health_m = health_m.sort_values("straight_line_distance_m")

health_cols = [
    c for c in [
        "name", "amenity", "healthcare", "operator",
        "straight_line_distance_m"
    ] if c in health_m.columns
]

print("\nNEAREST HEALTHCARE FACILITIES — STRAIGHT-LINE DISTANCE")
print(health_m[health_cols].head(10).to_string(index=False))

# Save point and nearby context.
point_gdf = gpd.GeoDataFrame(
    [{
        "candidate_id": "BHY-30M-C6941365ED",
        "road_osm_id": "way:371443349",
        "ford_osm_id": "way:929704234",
        "evidence_type": "OSM line geometry intersection",
        "field_verified": False,
        "geometry": point
    }],
    geometry="geometry",
    crs=metric
).to_crs("EPSG:4326")

point_gdf.to_file(out / "ford_crossing_point.geojson", driver="GeoJSON")
nearby_roads.to_crs("EPSG:4326").to_file(
    out / "nearby_roads_100m.geojson", driver="GeoJSON"
)

health_m.head(10).to_crs("EPSG:4326").to_file(
    out / "nearest_healthcare_facilities.geojson", driver="GeoJSON"
)

if not nearby_roads.empty:
    nearby_roads[road_cols].to_csv(
        out / "nearby_roads_100m.csv", index=False
    )

health_m[health_cols].head(10).to_csv(
    out / "nearest_healthcare_straight_line.csv", index=False
)

metadata = {
    "candidate_id": "BHY-30M-C6941365ED",
    "crossing_road": "way:371443349",
    "mapped_ford": "way:929704234",
    "crossing_latitude": point_wgs.y,
    "crossing_longitude": point_wgs.x,
    "nearby_road_search_radius_m": 100,
    "healthcare_distance_method": "straight-line Euclidean distance",
    "limitations": [
        "No field verification.",
        "No confirmed flood depth or duration.",
        "Straight-line healthcare distances are not travel distances.",
        "Road-network connectivity and travel times have not been calculated.",
        "OSM mapping completeness is unknown."
    ]
}
(out / "screening_metadata.json").write_text(
    json.dumps(metadata, indent=2),
    encoding="utf-8"
)

print("\nSCREENING PACKAGE CREATED:", out)
print("This is a location and access screening, not a flood-risk finding.")
