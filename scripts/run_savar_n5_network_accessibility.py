"""Savar N5 reported-event location: baseline vs hypothetical road-segment closure.

This is a network stress test anchored to a media-reported 2023 waterlogging location.
It is NOT evidence that the selected OSM segment was fully closed during the event.
Run from the repository root or use the companion GitHub Actions workflow.
"""
from __future__ import annotations

import hashlib
import json
import math
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import geopandas as gpd
import networkx as nx
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ROADS_PATH = ROOT / "data/processed/savar/transport_network/savar_roads_buffer_2km.geojson"
FACILITIES_PATH = ROOT / "data/processed/savar/essential_facilities/savar_healthcare_facilities_buffer_2km.geojson"
EVENT_PATH = ROOT / "data/processed/savar/observed_flood_evidence/savar_reported_waterlogging_evidence_2023.geojson"
OUT = ROOT / "data/processed/savar/network_resilience/n5_event_accessibility_v4"

TARGET_CRS = "EPSG:32646"
TARGET_WAY_ID = "384957857"
EVENT_ID = "SAV-FLOOD-2023-001"
MAX_EVENT_SNAP_M = 200.0
MAX_EDGE_MATCH_HAUSDORFF_M = 1.0


def normalize_id(value: Any) -> str | None:
    if value is None or pd.isna(value):
        return None
    try:
        number = float(value)
        if math.isfinite(number) and number.is_integer():
            return str(int(number))
    except (TypeError, ValueError):
        pass
    return str(value)


def tag_text(value: Any) -> str:
    if value is None or pd.isna(value):
        return ""
    return str(value).strip().lower()


def access_is_routable(row: Any) -> bool:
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


def oneway_direction(
    value: Any,
    junction_value: Any = None,
    highway_value: Any = None,
    conditional_value: Any = None,
) -> str:
    if tag_text(conditional_value):
        return "unknown"
    normalized = tag_text(value)
    if normalized in {"yes", "true", "1"}:
        return "forward"
    if normalized == "-1":
        return "reverse"
    if normalized in {"no", "false", "0"}:
        return "both"
    if not normalized:
        implicit = (
            tag_text(junction_value) in {"roundabout", "circular"}
            or tag_text(highway_value) in {"motorway", "motorway_link"}
        )
        return "forward" if implicit else "both"
    return "unknown"

def format_date_only(value: Any) -> str:
    """Format a date-like source field without inventing a time of day."""
    if hasattr(value, "date"):
        return value.date().isoformat()
    return str(value).split("T", 1)[0].split(" ", 1)[0]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_graph(roads: gpd.GeoDataFrame) -> tuple[nx.MultiDiGraph, dict[str, Any]]:
    graph = nx.MultiDiGraph()
    all_node_samples: dict[str, list[tuple[float, float]]] = {}
    routable_node_samples: dict[str, list[tuple[float, float]]] = {}
    skipped = 0
    invalid_geometry_features = 0
    zero_length_features = 0
    unknown_direction_features = 0
    access_restricted_features = 0
    routable_road_features = 0
    oneway_counts = {"forward": 0, "reverse": 0, "both": 0, "unknown": 0}
    road_class_counts: dict[str, int] = {}

    for segment_id, row in roads.iterrows():
        geom = row.geometry
        if geom is None or geom.is_empty or geom.geom_type != "LineString":
            skipped += 1
            continue
        if not geom.is_valid:
            invalid_geometry_features += 1
            skipped += 1
            continue
        u = normalize_id(row.get("u"))
        v = normalize_id(row.get("v"))
        coords = list(geom.coords)
        if u is None or v is None or len(coords) < 2:
            skipped += 1
            continue
        start = (float(coords[0][0]), float(coords[0][1]))
        end = (float(coords[-1][0]), float(coords[-1][1]))
        length_m = float(geom.length)
        if not math.isfinite(length_m) or length_m <= 0:
            zero_length_features += 1
            skipped += 1
            continue
        all_node_samples.setdefault(u, []).append(start)
        all_node_samples.setdefault(v, []).append(end)

        if not access_is_routable(row):
            access_restricted_features += 1
            continue
        direction = oneway_direction(
            row.get("oneway"), row.get("junction"), row.get("highway"), row.get("oneway:conditional")
        )
        oneway_counts[direction] += 1
        if direction == "unknown":
            unknown_direction_features += 1
            continue

        routable_road_features += 1
        routable_node_samples.setdefault(u, []).append(start)
        routable_node_samples.setdefault(v, []).append(end)
        highway_value = row.get("highway")
        highway = "" if highway_value is None or pd.isna(highway_value) else str(highway_value)
        road_class_counts[highway or "unspecified"] = (
            road_class_counts.get(highway or "unspecified", 0) + 1
        )
        way_id = normalize_id(row.get("id"))
        edge = {
            "length_m": length_m,
            "osm_way_id": way_id,
            "segment_id": str(segment_id),
            "highway": highway,
        }
        if direction in {"forward", "both"}:
            graph.add_edge(u, v, **edge)
        if direction in {"reverse", "both"}:
            graph.add_edge(v, u, **edge)

    spreads: dict[str, float] = {}
    for node_id, samples in all_node_samples.items():
        spread = max(
            (
                math.hypot(first[0] - second[0], first[1] - second[1])
                for index, first in enumerate(samples)
                for second in samples[index + 1 :]
            ),
            default=0.0,
        )
        spreads[node_id] = float(spread)
        routable_samples = routable_node_samples.get(node_id, [])
        if not routable_samples:
            continue
        xs = [point[0] for point in routable_samples]
        ys = [point[1] for point in routable_samples]
        graph.add_node(
            node_id,
            x=float(pd.Series(xs).median()),
            y=float(pd.Series(ys).median()),
            coordinate_spread_m=float(spread),
            coordinate_sample_count=len(samples),
            routable_coordinate_sample_count=len(routable_samples),
        )

    weak_component_sizes = sorted(
        (len(component) for component in nx.weakly_connected_components(graph)),
        reverse=True,
    )
    strong_component_sizes = sorted(
        (len(component) for component in nx.strongly_connected_components(graph)),
        reverse=True,
    )
    outliers = [
        {"node_id": node_id, "spread_m": spread, "sample_count": len(all_node_samples[node_id])}
        for node_id, spread in spreads.items()
        if spread > 1.0
    ]
    spread_summary = {
        "road_features": int(len(roads)),
        "routable_road_features": routable_road_features,
        "unknown_direction_features": unknown_direction_features,
        "access_restricted_features": access_restricted_features,
        "unique_osm_node_ids": len(all_node_samples),
        "nodes": graph.number_of_nodes(),
        "directed_edges": graph.number_of_edges(),
        "weakly_connected_components": len(weak_component_sizes),
        "largest_weak_component_nodes": weak_component_sizes[0] if weak_component_sizes else 0,
        "strongly_connected_components": len(strong_component_sizes),
        "largest_strong_component_nodes": (
            strong_component_sizes[0] if strong_component_sizes else 0
        ),
        "isolated_nodes": len(list(nx.isolates(graph))),
        "oneway_segment_counts": oneway_counts,
        "road_class_counts": dict(sorted(road_class_counts.items())),
        "invalid_geometry_features": invalid_geometry_features,
        "zero_length_features": zero_length_features,
        "nodes_spread_over_1m": len(outliers),
        "nodes_spread_over_5m": sum(value > 5 for value in spreads.values()),
        "nodes_spread_over_10m": sum(value > 10 for value in spreads.values()),
        "nodes_spread_over_30m": sum(value > 30 for value in spreads.values()),
        "maximum_node_coordinate_spread_m": max(spreads.values(), default=0.0),
        "skipped_road_features": skipped,
        "nodes_with_spread_over_1m": outliers,
    }
    if graph.number_of_nodes() == 0 or graph.number_of_edges() == 0:
        raise RuntimeError("The Savar road dataset did not produce a routable graph.")
    return graph, spread_summary

def validate_node_coordinate_consistency(summary: dict[str, Any]) -> None:
    """Fail closed rather than routing through conflicting reused OSM node IDs."""
    count = int(summary.get("nodes_spread_over_1m", 0))
    if count:
        maximum = float(summary.get("maximum_node_coordinate_spread_m", 0.0))
        raise RuntimeError(
            f"Refusing to route: {count} OSM node IDs have endpoint spread over 1 m "
            f"(maximum {maximum:.3f} m). Review the topology before recomputing routes."
        )


def facility_access_point(geometry: Any) -> Any:
    """Use mapped point locations directly; use a polygon representative point otherwise.

    Representative points are only location proxies, not verified facility entrances.
    """
    if geometry is None or geometry.is_empty:
        return None
    return geometry if geometry.geom_type == "Point" else geometry.representative_point()


def nearest_node(point: Any, graph: nx.MultiDiGraph) -> tuple[str, float]:
    best_id = None
    best_distance = float("inf")
    x, y = float(point.x), float(point.y)
    for node_id, attrs in graph.nodes(data=True):
        distance = math.hypot(x - attrs["x"], y - attrs["y"])
        if distance < best_distance:
            best_id = node_id
            best_distance = distance
    if best_id is None:
        raise RuntimeError("Cannot snap to an empty road graph.")
    return str(best_id), float(best_distance)


def route_result(
    graph: nx.MultiDiGraph,
    source: str,
    target: str,
    target_segment_id: str | None = None,
) -> dict[str, Any]:
    try:
        path = nx.shortest_path(graph, source, target, weight="length_m")
        distance = float(nx.shortest_path_length(graph, source, target, weight="length_m"))
        uses_target = False
        for u, v in zip(path[:-1], path[1:]):
            options = graph.get_edge_data(u, v, default={})
            if not options:
                continue
            chosen = min(options.values(), key=lambda edge: edge["length_m"])
            if target_segment_id is not None and chosen.get("segment_id") == target_segment_id:
                uses_target = True
        return {
            "status": "reachable",
            "distance_m": distance,
            "edge_count": max(0, len(path) - 1),
            "uses_event_segment": uses_target,
        }
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return {
            "status": "unreachable",
            "distance_m": None,
            "edge_count": None,
            "uses_event_segment": None,
        }


def compare_routes(
    baseline: dict[str, Any], disrupted: dict[str, Any]
) -> tuple[float | None, float | None, str]:
    if baseline["status"] != "reachable":
        return None, None, "baseline_unreachable"
    if disrupted["status"] != "reachable":
        return None, None, "newly_unreachable"
    delta = float(disrupted["distance_m"] - baseline["distance_m"])
    pct = (
        100.0 * delta / baseline["distance_m"]
        if baseline["distance_m"] and baseline["distance_m"] > 0
        else None
    )
    effect = "longer" if delta > 0.01 else "unchanged_or_shorter"
    return delta, pct, effect


def main() -> int:
    if OUT.exists():
        raise FileExistsError(
            f"Output already exists: {OUT}. Use a new version folder; do not overwrite evidence."
        )
    for path in (ROADS_PATH, FACILITIES_PATH, EVENT_PATH):
        if not path.is_file():
            raise FileNotFoundError(path)

    roads = gpd.read_file(ROADS_PATH)
    facilities = gpd.read_file(FACILITIES_PATH)
    events = gpd.read_file(EVENT_PATH)
    for name, frame in (("roads", roads), ("facilities", facilities), ("events", events)):
        if frame.crs is None:
            raise ValueError(f"{name} input has no CRS.")

    required = {"u", "v", "id", "oneway"}
    missing = required - set(roads.columns)
    if missing:
        raise ValueError(f"Road input is missing columns: {sorted(missing)}")

    landmark = events.loc[events["feature_role"] == "reported_event_landmark_reference"]
    event_edge = events.loc[events["feature_role"] == "nearest_osm_road_edge"]
    if len(landmark) != 1 or len(event_edge) != 1:
        raise ValueError("Expected exactly one reported-event landmark and one nearest OSM road edge.")
    if str(landmark.iloc[0].get("evidence_id")) != EVENT_ID:
        raise ValueError("Unexpected event ID in Savar evidence layer.")
    if normalize_id(event_edge.iloc[0].get("osm_way_id")) != TARGET_WAY_ID:
        raise ValueError("The event evidence no longer references the expected N5 OSM way.")

    roads_m = roads.to_crs(TARGET_CRS)
    facilities_m = facilities.to_crs(TARGET_CRS)
    events_m = events.to_crs(TARGET_CRS)
    landmark_m = events_m.loc[
        events_m["feature_role"] == "reported_event_landmark_reference"
    ].geometry.iloc[0]
    event_line_m = events_m.loc[
        events_m["feature_role"] == "nearest_osm_road_edge"
    ].geometry.iloc[0]

    candidate_rows = roads_m.loc[
        (roads_m["id"].map(normalize_id) == TARGET_WAY_ID)
        & roads_m.apply(
            lambda row: access_is_routable(row) and oneway_direction(
                row.get("oneway"), row.get("junction"), row.get("highway"), row.get("oneway:conditional")
            ) != "unknown",
            axis=1,
        )
    ]
    if candidate_rows.empty:
        raise RuntimeError(f"OSM way {TARGET_WAY_ID} is absent from the current road inventory.")
    distances = candidate_rows.geometry.apply(lambda geom: geom.hausdorff_distance(event_line_m))
    target_index = distances.idxmin()
    edge_match_distance = float(distances.loc[target_index])
    if edge_match_distance > MAX_EDGE_MATCH_HAUSDORFF_M:
        raise RuntimeError(
            f"Could not uniquely match the reported N5 road segment: "
            f"Hausdorff distance {edge_match_distance:.2f} m exceeds "
            f"{MAX_EDGE_MATCH_HAUSDORFF_M:.2f} m."
        )

    target_row = roads_m.loc[target_index]
    target_segment_id = str(target_index)
    target_u = normalize_id(target_row["u"])
    target_v = normalize_id(target_row["v"])
    target_oneway = oneway_direction(
        target_row.get("oneway"), target_row.get("junction"), target_row.get("highway"), target_row.get("oneway:conditional")
    )
    target_length_m = float(target_row.geometry.length)

    graph, node_spread = build_graph(roads_m)
    validate_node_coordinate_consistency(node_spread)
    target_coords = list(target_row.geometry.coords)
    target_start_point = gpd.points_from_xy(
        [target_coords[0][0]], [target_coords[0][1]], crs=TARGET_CRS
    )[0]
    target_end_point = gpd.points_from_xy(
        [target_coords[-1][0]], [target_coords[-1][1]], crs=TARGET_CRS
    )[0]
    start_snap_m = float(landmark_m.distance(target_start_point))
    end_snap_m = float(landmark_m.distance(target_end_point))
    if start_snap_m <= end_snap_m:
        event_node = target_u
        event_snap_m = start_snap_m
        event_endpoint = "u"
    else:
        event_node = target_v
        event_snap_m = end_snap_m
        event_endpoint = "v"
    event_to_segment_m = float(landmark_m.distance(event_line_m))
    if event_snap_m > MAX_EVENT_SNAP_M:
        raise RuntimeError(
            f"Reported event landmark is {event_snap_m:.1f} m from the nearest endpoint "
            f"of the matched N5 segment, exceeding the {MAX_EVENT_SNAP_M:.0f} m review threshold."
        )
    if event_node not in graph:
        raise RuntimeError("The selected N5 segment endpoint is absent from the routable graph.")

    graph_closed = graph.copy()
    removed_edges = []
    for u, v, key, data in list(graph_closed.edges(keys=True, data=True)):
        if data.get("segment_id") == target_segment_id:
            removed_edges.append((u, v, key))
            graph_closed.remove_edge(u, v, key)
    if not removed_edges:
        raise RuntimeError("The matched event road segment was not present in the routing graph.")

    facility_rows = []
    for row in facilities_m.itertuples():
        access_point = facility_access_point(row.geometry)
        if access_point is None:
            continue
        facility_node, snap_m = nearest_node(access_point, graph)
        facility_id = normalize_id(getattr(row, "id", None)) or "unknown"
        facility_name = getattr(row, "name", None)
        amenity = getattr(row, "amenity", None)
        healthcare = getattr(row, "healthcare", None)
        if healthcare is not None and not pd.isna(healthcare) and str(healthcare).strip():
            category = str(healthcare)
        elif amenity is not None and not pd.isna(amenity) and str(amenity).strip():
            category = str(amenity)
        else:
            category = "unspecified"
        forward_base = route_result(graph, event_node, facility_node, target_segment_id)
        forward_closed = route_result(graph_closed, event_node, facility_node)
        reverse_base = route_result(graph, facility_node, event_node, target_segment_id)
        reverse_closed = route_result(graph_closed, facility_node, event_node)
        f_delta, f_pct, f_effect = compare_routes(forward_base, forward_closed)
        r_delta, r_pct, r_effect = compare_routes(reverse_base, reverse_closed)
        facility_rows.append({
            "facility_id": facility_id,
            "facility_name": (
                str(facility_name)
                if facility_name is not None and not pd.isna(facility_name) and str(facility_name).strip()
                else "Unnamed facility"
            ),
            "facility_category": category,
            "facility_node": facility_node,
            "facility_snap_distance_m": snap_m,
            "facility_snap_method": (
                "mapped_point" if row.geometry.geom_type == "Point" else "polygon_representative_point"
            ),
            "event_to_facility_baseline_status": forward_base["status"],
            "event_to_facility_baseline_distance_m": forward_base["distance_m"],
            "event_to_facility_baseline_uses_n5_segment": forward_base["uses_event_segment"],
            "event_to_facility_closure_status": forward_closed["status"],
            "event_to_facility_closure_distance_m": forward_closed["distance_m"],
            "event_to_facility_detour_m": f_delta,
            "event_to_facility_detour_percent": f_pct,
            "event_to_facility_effect": f_effect,
            "facility_to_event_baseline_status": reverse_base["status"],
            "facility_to_event_baseline_distance_m": reverse_base["distance_m"],
            "facility_to_event_baseline_uses_n5_segment": reverse_base["uses_event_segment"],
            "facility_to_event_closure_status": reverse_closed["status"],
            "facility_to_event_closure_distance_m": reverse_closed["distance_m"],
            "facility_to_event_detour_m": r_delta,
            "facility_to_event_detour_percent": r_pct,
            "facility_to_event_effect": r_effect,
        })

    df = pd.DataFrame(facility_rows)
    if df.empty:
        raise RuntimeError("No healthcare facilities were available for route analysis.")

    def direction_summary(direction: str) -> dict[str, Any]:
        base_status = f"{direction}_baseline_status"
        closure_status = f"{direction}_closure_status"
        effect = f"{direction}_effect"
        detour_column = f"{direction}_detour_m"
        reachable_base = int((df[base_status] == "reachable").sum())
        reachable_after = int((df[closure_status] == "reachable").sum())
        newly_unreachable = int(
            ((df[base_status] == "reachable") & (df[closure_status] == "unreachable")).sum()
        )
        longer = int((df[effect] == "longer").sum())
        detours = df.loc[df[detour_column].notna(), detour_column]
        affected_detours = df.loc[df[effect] == "longer", detour_column]
        return {
            "baseline_reachable": reachable_base,
            "closure_reachable": reachable_after,
            "newly_unreachable": newly_unreachable,
            "facilities_with_longer_routes": longer,
            "median_detour_m_all_routes": float(detours.median()) if len(detours) else None,
            "median_detour_m_affected_routes": (
                float(affected_detours.median()) if len(affected_detours) else None
            ),
            "maximum_detour_m": float(detours.max()) if len(detours) else None,
        }

    event_to_facility = direction_summary("event_to_facility")
    facility_to_event = direction_summary("facility_to_event")
    summary = {
        "analysis": "Savar reported N5 waterlogging location: OSM baseline versus hypothetical single-segment closure",
        "event_id": EVENT_ID,
        "event_date": format_date_only(landmark.iloc[0].get("event_date")),
        "event_source_url": str(landmark.iloc[0].get("source_url")),
        "event_evidence_class": str(landmark.iloc[0].get("evidence_class")),
        "event_location_basis": str(landmark.iloc[0].get("location_source")),
        "study_id": "savar",
        "target_osm_way_id": TARGET_WAY_ID,
        "target_osm_segment_id": target_segment_id,
        "target_segment_length_m": target_length_m,
        "target_segment_oneway": target_oneway,
        "target_segment_u": target_u,
        "target_segment_v": target_v,
        "target_edge_hausdorff_match_m": edge_match_distance,
        "event_segment_nearest_endpoint_node": event_node,
        "event_segment_nearest_endpoint": event_endpoint,
        "event_landmark_to_nearest_segment_endpoint_m": event_snap_m,
        "event_landmark_to_target_segment_m": event_to_segment_m,
        "event_endpoint_node_coordinate_spread_m": float(
            graph.nodes[event_node].get("coordinate_spread_m", 0.0)
        ),
        "target_u_node_coordinate_spread_m": float(
            graph.nodes[target_u].get("coordinate_spread_m", 0.0)
        ),
        "target_v_node_coordinate_spread_m": float(
            graph.nodes[target_v].get("coordinate_spread_m", 0.0)
        ),
        "graph_nodes": graph.number_of_nodes(),
        "graph_directed_edges_before_closure": graph.number_of_edges(),
        "graph_unique_osm_node_ids": node_spread["unique_osm_node_ids"],
        "graph_routable_road_features": node_spread["routable_road_features"],
        "graph_unknown_direction_features": node_spread["unknown_direction_features"],
        "graph_access_restricted_features": node_spread["access_restricted_features"],
        "graph_oneway_segment_counts": node_spread["oneway_segment_counts"],
        "graph_weakly_connected_components": node_spread["weakly_connected_components"],
        "graph_largest_weak_component_nodes": node_spread["largest_weak_component_nodes"],
        "graph_isolated_nodes": node_spread["isolated_nodes"],
        "directed_edges_removed": len(removed_edges),
        "healthcare_facility_count": len(df),
        "facility_snap_quality": {
            "median_snap_distance_m": float(df["facility_snap_distance_m"].median()),
            "maximum_snap_distance_m": float(df["facility_snap_distance_m"].max()),
            "facilities_snapped_over_50m": int((df["facility_snap_distance_m"] > 50).sum()),
            "facilities_snapped_over_100m": int((df["facility_snap_distance_m"] > 100).sum()),
        },
        "event_to_facility_baseline_unreachable_ids": df.loc[
            df["event_to_facility_baseline_status"] == "unreachable", "facility_id"
        ].astype(str).tolist(),
        "facility_to_event_baseline_unreachable_ids": df.loc[
            df["facility_to_event_baseline_status"] == "unreachable", "facility_id"
        ].astype(str).tolist(),
        "event_to_facility": event_to_facility,
        "facility_to_event": facility_to_event,
        "node_coordinate_quality": node_spread,
        "scenario_assumption": (
            "One OSM road segment nearest the media-reported event landmark is removed completely. "
            "The source reports waterlogging-related traffic disruption but does not establish a full road closure."
        ),
        "limitations": [
            "The 2023 event location is a media-reported landmark proxy, not exact event GPS.",
            "The selected N5 segment is the nearest OSM road-edge proxy, not a surveyed flooded segment.",
            "The full edge removal is hypothetical; no source confirms that the road was fully closed.",
            "OSM roads, one-way tags, facility points and network connectivity are not field verified.",
            "Roads tagged reversible, alternating or with unrecognized one-way values are excluded because a static extract cannot establish their permitted direction.",
            "Routes are network distances, not travel times; traffic, capacity and emergency-vehicle rules are not modelled.",
            "The network retains complete OSM segments intersecting a 2 km metric buffer; roads beyond the buffer may be omitted.",
            "Nearest-node snapping introduces positional error; per-facility snap distances are reported.",
            "Polygon facility features use representative points, not verified public entrances or driveway access points.",
            "The analysis does not establish water depth, hydraulic cause, flood extent or drain connectivity.",
        ],
    }

    OUT.mkdir(parents=True, exist_ok=False)
    df.to_csv(OUT / "healthcare_route_closure_comparison.csv", index=False)
    (OUT / "analysis_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    metadata = {
        "generated_utc": datetime.now(UTC).isoformat(),
        "target_crs": TARGET_CRS,
        "network_buffer_m": 2000,
        "network_geometry_policy": "Complete OSM road geometries intersecting the 2 km metric buffer; no line clipping.",
        "road_source": str(ROADS_PATH.relative_to(ROOT)),
        "facility_source": str(FACILITIES_PATH.relative_to(ROOT)),
        "event_source": str(EVENT_PATH.relative_to(ROOT)),
        "road_source_sha256": sha256_file(ROADS_PATH),
        "facility_source_sha256": sha256_file(FACILITIES_PATH),
        "event_source_sha256": sha256_file(EVENT_PATH),
        "network_method": "OSM u/v endpoint-node MultiDiGraph; motor-vehicle access tags respected; conditional/unknown direction excluded; untagged roundabouts and motorway classes one-way",
        "distance_method": "Projected LineString geometry length in metres",
        "closure_method": "Remove only the matched road feature segment, not every segment in the parent OSM way",
        "target_segment_match": "Minimum Hausdorff distance to the event evidence road-edge geometry; must be <= 1 m",
        "route_directions": ["reported event location to healthcare facility", "healthcare facility to reported event location"],
    }
    (OUT / "analysis_metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"Outputs written to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
