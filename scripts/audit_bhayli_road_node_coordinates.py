from pathlib import Path
from collections import defaultdict
import math
import pandas as pd
import geopandas as gpd

ROADS_PATH = Path("data/processed/bhayli/transport_network/bhayli_roads.geojson")
OUT = Path("data/processed/bhayli/engineering/road_node_coordinate_audit_v1")

if OUT.exists():
    raise FileExistsError(f"{OUT} already exists. Choose a new version directory.")

roads = gpd.read_file(ROADS_PATH).to_crs("EPSG:32643")

# Each OSM graph node should have a consistent coordinate across all
# road segments that reference it.
observations = defaultdict(list)

for row in roads.itertuples():
    geom = row.geometry
    if geom is None or geom.is_empty or geom.geom_type != "LineString":
        continue

    coords = list(geom.coords)
    if len(coords) < 2:
        continue

    way_id = str(row.id)
    highway = str(row.highway) if pd.notna(row.highway) else ""

    observations[str(row.u)].append({
        "node_id": str(row.u),
        "endpoint": "u",
        "way_id": way_id,
        "highway": highway,
        "x": float(coords[0][0]),
        "y": float(coords[0][1])
    })

    observations[str(row.v)].append({
        "node_id": str(row.v),
        "endpoint": "v",
        "way_id": way_id,
        "highway": highway,
        "x": float(coords[-1][0]),
        "y": float(coords[-1][1])
    })

summary = []
details = []

for node_id, records in observations.items():
    xs = [r["x"] for r in records]
    ys = [r["y"] for r in records]

    cx = sum(xs) / len(xs)
    cy = sum(ys) / len(ys)

    distances = [
        math.hypot(r["x"] - cx, r["y"] - cy)
        for r in records
    ]

    max_pairwise = 0.0
    for i in range(len(records)):
        for j in range(i + 1, len(records)):
            d = math.hypot(
                records[i]["x"] - records[j]["x"],
                records[i]["y"] - records[j]["y"]
            )
            max_pairwise = max(max_pairwise, d)

    summary.append({
        "node_id": node_id,
        "endpoint_observations": len(records),
        "unique_road_ways": len(set(r["way_id"] for r in records)),
        "max_distance_from_mean_m": max(distances),
        "max_pairwise_spread_m": max_pairwise,
        "mean_x": cx,
        "mean_y": cy
    })

    if max_pairwise > 1:
        for record in records:
            details.append({
                **record,
                "distance_from_mean_m": math.hypot(
                    record["x"] - cx,
                    record["y"] - cy
                ),
                "node_max_pairwise_spread_m": max_pairwise
            })

summary_df = pd.DataFrame(summary)
details_df = pd.DataFrame(details)

summary_df = summary_df.sort_values(
    "max_pairwise_spread_m", ascending=False
)

OUT.mkdir(parents=True, exist_ok=False)

summary_df.to_csv(OUT / "node_coordinate_spread_summary.csv", index=False)
details_df.to_csv(OUT / "node_coordinate_spread_details.csv", index=False)

print("\nNODE COORDINATE CONSISTENCY")
print("=" * 75)
print("Unique graph nodes:", len(summary_df))
print("Nodes with spread > 1m:", int((summary_df.max_pairwise_spread_m > 1).sum()))
print("Nodes with spread > 5m:", int((summary_df.max_pairwise_spread_m > 5).sum()))
print("Nodes with spread > 10m:", int((summary_df.max_pairwise_spread_m > 10).sum()))
print("Nodes with spread > 30m:", int((summary_df.max_pairwise_spread_m > 30).sum()))
print("Maximum pairwise spread:",
      round(summary_df.max_pairwise_spread_m.max(), 3), "m")

print("\nTOP 20 INCONSISTENT NODES")
print(summary_df.head(20).to_string(index=False))

print("\nDETAILS FOR THE CANDIDATE JUNCTION NODES")
target_nodes = ["3750038385", "8621899164"]

for node_id in target_nodes:
    print(f"\nNODE {node_id}")
    subset = details_df[details_df.node_id == node_id]
    if subset.empty:
        print("No coordinate discrepancy above 1m.")
    else:
        print(subset.to_string(index=False))

print("\nOUTPUT:", OUT)
print("No source files modified.")
