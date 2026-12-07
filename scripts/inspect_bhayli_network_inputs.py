from pathlib import Path
import geopandas as gpd
import pandas as pd
import json

base = Path("data/processed/bhayli/engineering/ford_service_access_screening_v1")

files = [
    base / "ford_crossing_point.geojson",
    base / "nearby_roads_100m.geojson",
    base / "nearest_healthcare_facilities.geojson",
    Path("data/processed/bhayli/transport_network/bhayli_roads.geojson"),
    Path("data/processed/bhayli/essential_facilities/bhayli_healthcare_facilities.geojson"),
]

for path in files:
    print("\n" + "=" * 85)
    print("FILE:", path)
    if not path.exists():
        print("MISSING")
        continue

    gdf = gpd.read_file(path)
    print("Features:", len(gdf))
    print("CRS:", gdf.crs)
    print("Geometry types:", gdf.geom_type.value_counts().to_dict())
    print("Columns:", list(gdf.columns))

    useful = [
        c for c in [
            "id", "osm_type", "u", "v", "highway", "name",
            "amenity", "healthcare", "operator", "ford",
            "bridge", "candidate_id", "geometry"
        ] if c in gdf.columns
    ]

    if useful:
        print("\nSample attributes:")
        print(gdf[useful].drop(columns=["geometry"], errors="ignore").head(8).to_string(index=False))

    if path.name == "bhayli_roads.geojson":
        for col in ["u", "v", "id", "highway", "length"]:
            if col in gdf.columns:
                print(f"{col} nulls:", int(gdf[col].isna().sum()))

        if "u" in gdf.columns and "v" in gdf.columns:
            print("Unique u nodes:", gdf["u"].nunique())
            print("Unique v nodes:", gdf["v"].nunique())

metadata = base / "screening_metadata.json"
if metadata.exists():
    print("\n" + "=" * 85)
    print("SCREENING METADATA")
    print(json.dumps(json.loads(metadata.read_text(encoding="utf-8")), indent=2))

print("\nInspection complete. No files modified.")
