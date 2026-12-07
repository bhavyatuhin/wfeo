from pathlib import Path
import math
import pandas as pd
import geopandas as gpd
import networkx as nx

ROOT = Path(".")
ROADS = ROOT / "data/processed/bhayli/transport_network/bhayli_roads.geojson"
FACILITIES = ROOT / "data/processed/bhayli/engineering/ford_service_access_screening_v1/nearest_healthcare_facilities.geojson"
CROSSING = ROOT / "data/processed/bhayli/engineering/ford_service_access_screening_v1/ford_crossing_point.geojson"
AUDIT = ROOT / "data/processed/bhayli/engineering/road_node_coordinate_audit_v1/node_coordinate_spread_summary.csv"

OUT = ROOT / "data/processed/bhayli/engineering/route_topology_impact_audit_v1"

if OUT.exists():
    raise FileExistsError(f"Output exists: {OUT}. Choose a new version.")

roads = gpd.read_file(ROADS).to_crs("EPSG:32643")
facilities = gpd.read_file(FACILITIES).to_crs("EPSG:32643")
crossing = gpd.read_file(CROSSING).to_crs("EPSG:32643")
audit = pd.read_csv(AUDIT)

bad_nodes = set(
    audit.loc[audit["max_pairwise_spread_m"] > 1, "node_id"].astype(str)
)

G = nx.MultiDiGraph()
node_samples = {}

def add_sample(node, xy):
    node = str(node)
    node_samples.setdefault(node, []).append((float(xy[0]), float(xy[1])))

def oneway_state(value):
    if value is None or pd.isna(value):
        return "both"
    value = str(value).strip().lower()
    if value in {"yes", "true", "1"}:
        return "forward"
    if value == "-1":
        return "reverse"
    return "both"

for row in roads.itertuples():
    geom = row.geometry
    if geom is None or geom.is_empty or geom.geom_type != "LineString":
        continue

    coords = list(geom.coords)
    if len(coords) < 2:
        continue

    u, v = str(row.u), str(row.v)
    add_sample(u, coords[0])
    add_sample(v, coords[-1])

    length = float(geom.length)
    if not math.isfinite(length) or length <= 0:
        continue

    way_id = str(int(row.id))
    state = oneway_state(row.oneway)

    if state in {"both", "forward"}:
        G.add_edge(u, v, length_m=length, osm_way_id=way_id)

    if state in {"both", "reverse"}:
        G.add_edge(v, u, length_m=length, osm_way_id=way_id)

node_xy = {}
for node, samples in node_samples.items():
    x = sum(p[0] for p in samples) / len(samples)
    y = sum(p[1] for p in samples) / len(samples)
    node_xy[node] = (x, y)

node_list = list(node_xy.items())

def snap(point):
    best_node = None
    best_dist = float("inf")
    for node, (x, y) in node_list:
        d = math.hypot(point.x - x, point.y - y)
        if d < best_dist:
            best_node, best_dist = node, d
    return best_node, best_dist

cross_node, cross_snap = snap(crossing.geometry.iloc[0])

def selected_edge_data(u, v):
    options = G.get_edge_data(u, v, default={})
    if not options:
        return None
    return min(options.values(), key=lambda d: d["length_m"])

results = []
route_nodes_rows = []

for facility in facilities.itertuples():
    source, source_snap = snap(facility.geometry)

    record = {
        "facility_id": str(facility.id),
        "facility_name": str(facility.name),
        "facility_snap_node": source,
        "facility_snap_distance_m": source_snap,
        "crossing_snap_node": cross_node,
        "crossing_snap_distance_m": cross_snap
    }

    try:
        path = nx.shortest_path(
            G, source, cross_node, weight="length_m"
        )

        distance = nx.shortest_path_length(
            G, source, cross_node, weight="length_m"
        )

        touched = sorted(set(path) & bad_nodes)

        ford_uses = []
        edge_way_ids = []

        for u, v in zip(path[:-1], path[1:]):
            edge = selected_edge_data(u, v)
            if edge is None:
                continue

            way_id = str(edge["osm_way_id"])
            edge_way_ids.append(way_id)

            if way_id == "929704234":
                ford_uses.append(way_id)

        record.update({
            "route_status": "reachable",
            "baseline_distance_m": distance,
            "route_node_count": len(path),
            "inconsistent_nodes_on_route": len(touched),
            "inconsistent_node_ids": ";".join(touched),
            "route_uses_mapped_ford_way": bool(ford_uses),
            "route_way_ids": ";".join(edge_way_ids)
        })

        for position, node in enumerate(path):
            route_nodes_rows.append({
                "facility_id": str(facility.id),
                "facility_name": str(facility.name),
                "path_position": position,
                "node_id": node,
                "node_is_inconsistent": node in bad_nodes
            })

    except (nx.NetworkXNoPath, nx.NodeNotFound):
        record.update({
            "route_status": "unreachable",
            "baseline_distance_m": None,
            "route_node_count": None,
            "inconsistent_nodes_on_route": None,
            "inconsistent_node_ids": "",
            "route_uses_mapped_ford_way": None,
            "route_way_ids": ""
        })

    results.append(record)

df = pd.DataFrame(results)
nodes_df = pd.DataFrame(route_nodes_rows)

OUT.mkdir(parents=True, exist_ok=False)
df.to_csv(OUT / "healthcare_route_topology_audit.csv", index=False)
nodes_df.to_csv(OUT / "healthcare_route_nodes.csv", index=False)

print("\nROUTE TOPOLOGY IMPACT")
print("=" * 90)
print(df[[
    "facility_name",
    "baseline_distance_m",
    "route_node_count",
    "inconsistent_nodes_on_route",
    "inconsistent_node_ids",
    "route_uses_mapped_ford_way"
]].to_string(index=False))

affected = df[df["inconsistent_nodes_on_route"].fillna(0) > 0]

print("\nSUMMARY")
print("Healthcare routes:", len(df))
print("Routes using mapped ford way:",
      int(df["route_uses_mapped_ford_way"].fillna(False).sum()))
print("Routes touching inconsistent nodes:", len(affected))
print("Unique inconsistent nodes encountered:",
      len(set(
          n
          for value in affected["inconsistent_node_ids"]
          for n in str(value).split(";")
          if n
      )))

print("\nOUTPUT:", OUT)
print("No source files modified.")
