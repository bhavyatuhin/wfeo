from pathlib import Path
import json
import math
import pandas as pd
import geopandas as gpd
import networkx as nx
from pyproj import Transformer

ROOT = Path(".")
ROADS_PATH = ROOT / "data/processed/bhayli/transport_network/bhayli_roads.geojson"
FACILITIES_PATH = ROOT / "data/processed/bhayli/engineering/ford_service_access_screening_v1/nearest_healthcare_facilities.geojson"
CROSSING_PATH = ROOT / "data/processed/bhayli/engineering/ford_service_access_screening_v1/ford_crossing_point.geojson"

OUT = ROOT / "data/processed/bhayli/engineering/ford_network_accessibility_v1"

FORD_WAY_ID = "929704234"
TARGET_CRS = "EPSG:32643"

if OUT.exists():
    raise FileExistsError(
        f"Output already exists: {OUT}\n"
        "Do not overwrite it. Change OUT to a new version name."
    )

for path in [ROADS_PATH, FACILITIES_PATH, CROSSING_PATH]:
    if not path.exists():
        raise FileNotFoundError(path)

print("Loading road and facility data...")
roads = gpd.read_file(ROADS_PATH)
facilities = gpd.read_file(FACILITIES_PATH)
crossing = gpd.read_file(CROSSING_PATH)

if roads.crs is None or facilities.crs is None or crossing.crs is None:
    raise ValueError("One or more input files have no CRS.")

if not {"u", "v", "id", "length", "oneway"}.issubset(roads.columns):
    raise ValueError("Road network is missing required columns.")

roads = roads.to_crs(TARGET_CRS)
facilities = facilities.to_crs(TARGET_CRS)
crossing = crossing.to_crs(TARGET_CRS)

transformer = Transformer.from_crs(TARGET_CRS, TARGET_CRS, always_xy=True)

# Build a directed graph. OSM one-way tags are respected.
G = nx.MultiDiGraph()
node_xy_samples = {}
unknown_direction_features = 0
access_restricted_features = 0

def add_node_sample(node_id, point):
    node_id = str(node_id)
    x, y = point
    node_xy_samples.setdefault(node_id, []).append((float(x), float(y)))

def tag_text(value):
    if value is None or pd.isna(value):
        return ""
    return str(value).strip().lower()


def access_is_routable(row):
    allowed = {"yes", "permissive", "destination", "designated", "official", "permit"}
    conditional_keys = (
        "motorcar:conditional",
        "motor_vehicle:conditional",
        "vehicle:conditional",
        "access:conditional",
    )
    # A static network cannot determine whether a time/condition-specific restriction applies.
    if any(tag_text(row.get(key)) for key in conditional_keys):
        return False
    for key in ("motorcar", "motor_vehicle", "vehicle", "access"):
        value = tag_text(row.get(key))
        if value:
            return value in allowed
    return True


def oneway_direction(value, junction_value=None, highway_value=None, conditional_value=None):
    if tag_text(conditional_value):
        return "unknown"
    tag = tag_text(value)
    if tag in {"yes", "true", "1"}:
        return "forward"
    if tag == "-1":
        return "reverse"
    if tag in {"no", "false", "0"}:
        return "both"
    if not tag:
        implicit = (
            tag_text(junction_value) in {"roundabout", "circular"}
            or tag_text(highway_value) in {"motorway", "motorway_link"}
        )
        return "forward" if implicit else "both"
    return "unknown"

print("Building routable graph...")
skipped = 0

for row in roads.itertuples():
    geom = row.geometry

    if geom is None or geom.is_empty or geom.geom_type != "LineString":
        skipped += 1
        continue

    u = str(row.u)
    v = str(row.v)

    coords = list(geom.coords)
    if len(coords) < 2:
        skipped += 1
        continue

    start = coords[0]
    end = coords[-1]

    weight = float(geom.length)
    if not math.isfinite(weight) or weight <= 0:
        skipped += 1
        continue

    if not access_is_routable(row):
        access_restricted_features += 1
        continue
    direction = oneway_direction(
        row.get("oneway"), row.get("junction"), row.get("highway"), row.get("oneway:conditional")
    )
    if direction == "unknown":
        unknown_direction_features += 1
        continue

    add_node_sample(u, start)
    add_node_sample(v, end)
    way_id = str(int(row.id)) if pd.notna(row.id) else ""
    edge_data = {
        "length_m": weight,
        "osm_way_id": way_id,
        "highway": str(row.highway) if pd.notna(row.highway) else "",
    }
    if direction in {"forward", "both"}:
        G.add_edge(u, v, **edge_data)
    if direction in {"reverse", "both"}:
        G.add_edge(v, u, **edge_data)

# Assign a stable projected coordinate to each graph node.
node_xy = {}
node_spread = []

for node_id, samples in node_xy_samples.items():
    xs = [p[0] for p in samples]
    ys = [p[1] for p in samples]
    x = sum(xs) / len(xs)
    y = sum(ys) / len(ys)

    node_xy[node_id] = (x, y)
    G.add_node(node_id, x=x, y=y)

    spread = max(
        math.hypot(px - x, py - y)
        for px, py in samples
    )
    node_spread.append(spread)

if not node_xy:
    raise RuntimeError("No graph nodes were created.")

print(f"Graph nodes: {G.number_of_nodes():,}")
print(f"Directed edges: {G.number_of_edges():,}")
print(f"Skipped road features: {skipped}")
print(f"Maximum repeated-node coordinate spread: {max(node_spread):.3f} m")

# Snap a point to its nearest graph node.
node_items = list(node_xy.items())

def nearest_node(point):
    x, y = point.x, point.y
    best_id = None
    best_distance = float("inf")

    for node_id, (nx_, ny_) in node_items:
        distance = math.hypot(x - nx_, y - ny_)
        if distance < best_distance:
            best_id = node_id
            best_distance = distance

    return best_id, best_distance

crossing_point = crossing.geometry.iloc[0]
crossing_node, crossing_snap_m = nearest_node(crossing_point)

print(f"\nCandidate point snapped to node: {crossing_node}")
print(f"Candidate snap distance: {crossing_snap_m:.2f} m")

facility_rows = []

for row in facilities.itertuples():
    node, snap_distance = nearest_node(row.geometry)

    facility_rows.append({
        "facility_id": str(row.id),
        "facility_name": str(row.name) if pd.notna(row.name) else "Unnamed facility",
        "facility_category": str(row.facility_category) if pd.notna(row.facility_category) else "",
        "facility_node": node,
        "facility_snap_distance_m": snap_distance,
        "straight_line_distance_m": (
            float(row.straight_line_distance_m)
            if hasattr(row, "straight_line_distance_m")
            and pd.notna(row.straight_line_distance_m)
            else None
        )
    })

# Create closure scenario by removing every directed edge belonging to the ford way.
G_closed = G.copy()
removed_edges = []

for u, v, key, data in list(G_closed.edges(keys=True, data=True)):
    if str(data.get("osm_way_id")) == FORD_WAY_ID:
        removed_edges.append((u, v, key))
        G_closed.remove_edge(u, v, key)

print(f"\nEdges removed in closure scenario: {len(removed_edges)}")

if not removed_edges:
    raise RuntimeError(
        f"Mapped ford way {FORD_WAY_ID} was not found in the routing graph."
    )

def route_result(graph, source, target):
    try:
        distance = nx.shortest_path_length(
            graph, source, target, weight="length_m"
        )
        path = nx.shortest_path(
            graph, source, target, weight="length_m"
        )

        uses_ford = False
        for a, b in zip(path[:-1], path[1:]):
            edge_options = graph.get_edge_data(a, b, default={})
            if not edge_options:
                continue

            chosen = min(
                edge_options.values(),
                key=lambda item: item.get("length_m", float("inf"))
            )
            if str(chosen.get("osm_way_id")) == FORD_WAY_ID:
                uses_ford = True

        return float(distance), len(path) - 1, uses_ford, "reachable"

    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return None, None, None, "unreachable"

results = []

print("\nCalculating healthcare routes...")

for facility in facility_rows:
    baseline = route_result(
        G, facility["facility_node"], crossing_node
    )
    closure = route_result(
        G_closed, facility["facility_node"], crossing_node
    )

    base_distance, base_edges, uses_ford, base_status = baseline
    close_distance, close_edges, _, close_status = closure

    detour = None
    detour_pct = None

    if base_distance is not None and close_distance is not None:
        detour = close_distance - base_distance
        if base_distance > 0:
            detour_pct = (detour / base_distance) * 100

    results.append({
        **facility,
        "candidate_snap_distance_m": crossing_snap_m,
        "baseline_route_status": base_status,
        "baseline_network_distance_m": base_distance,
        "baseline_route_edges": base_edges,
        "baseline_route_uses_ford_way": uses_ford,
        "closure_route_status": close_status,
        "closure_network_distance_m": close_distance,
        "closure_route_edges": close_edges,
        "closure_detour_m": detour,
        "closure_detour_percent": detour_pct
    })

OUT.mkdir(parents=True, exist_ok=False)

df = pd.DataFrame(results)
df.to_csv(OUT / "healthcare_route_closure_comparison.csv", index=False)

summary = {
    "analysis": "OSM road-network baseline versus hypothetical mapped-road closure",
    "candidate_id": str(crossing.iloc[0].get("candidate_id", "")),
    "mapped_ford_way_id": FORD_WAY_ID,
    "target_crs": TARGET_CRS,
    "graph_nodes": G.number_of_nodes(),
    "graph_directed_edges_before_closure": G.number_of_edges(),
    "directed_edges_removed": len(removed_edges),
    "candidate_snap_node": crossing_node,
    "candidate_snap_distance_m": crossing_snap_m,
    "facility_count": len(df),
    "baseline_reachable_count": int((df["baseline_route_status"] == "reachable").sum()),
    "closure_reachable_count": int((df["closure_route_status"] == "reachable").sum()),
    "baseline_routes_using_ford_way": int(df["baseline_route_uses_ford_way"].fillna(False).sum()),
    "facilities_with_longer_closure_routes": int(
        ((df["closure_detour_m"].notna()) & (df["closure_detour_m"] > 0.01)).sum()
    ),
    "facilities_unreachable_after_closure": int(
        (df["closure_route_status"] == "unreachable").sum()
    ),
    "limitations": [
        "OSM road geometry and connectivity are not field verified.",
        "The mapped ford tag does not prove a watercourse or hydraulic crossing.",
        "The closure is hypothetical and is not evidence of an observed flood closure.",
        "The analysis measures network distance, not travel time.",
        "Snapping to the nearest road node introduces positional uncertainty.",
        "Roads outside the downloaded study network are not represented.",
        "Healthcare facility locations and road access points are not field verified.",
        "The model does not establish emergency vehicle use or actual service disruption."
    ]
}

(OUT / "analysis_summary.json").write_text(
    json.dumps(summary, indent=2),
    encoding="utf-8"
)

metadata = {
    "road_source": str(ROADS_PATH),
    "facility_source": str(FACILITIES_PATH),
    "crossing_source": str(CROSSING_PATH),
    "closure_method": f"Removed all directed graph edges with OSM way ID {FORD_WAY_ID}",
    "distance_method": "Projected LineString geometry length in metres",
    "oneway_handling": "Known and implicit OSM one-way tags respected; conditional/unknown direction and restricted motor-vehicle access excluded",
    "node_coordinate_max_spread_m": max(node_spread),
    "skipped_road_features": skipped,
    "unknown_direction_features": unknown_direction_features,
    "access_restricted_features": access_restricted_features
}

(OUT / "analysis_metadata.json").write_text(
    json.dumps(metadata, indent=2),
    encoding="utf-8"
)

print("\n" + "=" * 75)
print("HEALTHCARE NETWORK ACCESSIBILITY — BASELINE VS CLOSURE")
print("=" * 75)

display_cols = [
    "facility_name",
    "baseline_network_distance_m",
    "baseline_route_uses_ford_way",
    "closure_network_distance_m",
    "closure_detour_m",
    "closure_route_status"
]

print(df[display_cols].to_string(index=False))

print("\nSUMMARY")
print(json.dumps(summary, indent=2))

print(f"\nOUTPUT PACKAGE: {OUT}")
print("No existing files were modified.")
