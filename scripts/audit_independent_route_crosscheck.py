#!/usr/bin/env python3
"""Cross-check the Savar N5 route results with SciPy's independent sparse-graph solver.

The primary analysis uses NetworkX. This audit rebuilds directed arcs from the same
versioned OSM features and uses scipy.sparse.csgraph.dijkstra to independently
recompute all 95 event/facility route distances before and after the single-segment
stress test. Agreement validates shortest-path computation against the same graph
inputs; it does not independently validate OSM completeness, event location, or
physical road conditions.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

ROOT = Path(__file__).resolve().parents[1]
ROADS = ROOT / "data/processed/savar/transport_network/savar_roads_buffer_2km.geojson"
RESULTS = ROOT / "data/processed/savar/network_resilience/n5_event_accessibility_v4"
CRS = "EPSG:32646"
ABS_TOLERANCE_M = 0.05
REL_TOLERANCE = 1e-6


def norm_id(value: Any) -> str | None:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    value = str(value).strip()
    if not value:
        return None
    try:
        number = float(value)
        if math.isfinite(number) and number.is_integer():
            return str(int(number))
    except ValueError:
        pass
    return value


def tag_text(value: Any) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    return str(value).strip().lower()


def access_is_routable(row: Any) -> bool:
    allowed = {"yes", "permissive", "destination", "designated", "official", "permit"}
    for key in ("motorcar", "motor_vehicle", "vehicle", "access"):
        value = tag_text(row.get(key))
        if value:
            return value in allowed
    return True


def oneway_direction(
    value: Any, junction: Any = None, highway: Any = None, conditional: Any = None
) -> str:
    if tag_text(conditional):
        return "unknown"
    value = tag_text(value)
    if value in {"yes", "true", "1"}:
        return "forward"
    if value == "-1":
        return "reverse"
    if value in {"no", "false", "0"}:
        return "both"
    if not value:
        return (
            "forward"
            if tag_text(junction) in {"roundabout", "circular"}
            or tag_text(highway) in {"motorway", "motorway_link"}
            else "both"
        )
    return "unknown"


def build_independent_arcs(
    roads: gpd.GeoDataFrame, target_segment_id: str
) -> tuple[list[tuple[str, str, float]], list[tuple[str, str, float]], dict[str, int]]:
    """Build arc lists without NetworkX; retain parallel arcs for count checks."""
    baseline: list[tuple[str, str, float]] = []
    closure: list[tuple[str, str, float]] = []
    counts = defaultdict(int)
    for index, row in roads.iterrows():
        geom = row.geometry
        if geom is None or geom.is_empty or geom.geom_type != "LineString" or not geom.is_valid:
            counts["skipped"] += 1
            continue
        u, v = norm_id(row.get("u")), norm_id(row.get("v"))
        length = float(geom.length)
        if not u or not v or u == v or not math.isfinite(length) or length <= 0:
            counts["skipped"] += 1
            continue
        if not access_is_routable(row):
            counts["access_restricted"] += 1
            continue
        direction = oneway_direction(
            row.get("oneway"), row.get("junction"), row.get("highway"),
            row.get("oneway:conditional"),
        )
        counts[f"direction_{direction}"] += 1
        if direction == "unknown":
            continue
        counts["routable_segments"] += 1
        segment_id = str(index)
        directed = []
        if direction in {"forward", "both"}:
            directed.append((u, v, length))
        if direction in {"reverse", "both"}:
            directed.append((v, u, length))
        baseline.extend(directed)
        if segment_id != target_segment_id:
            closure.extend(directed)
        else:
            counts["removed_arcs"] += len(directed)
    return baseline, closure, dict(counts)


def sparse_graph(
    arcs: list[tuple[str, str, float]], node_ids: list[str]
) -> csr_matrix:
    """Collapse parallel arcs to their minimum weight for a sparse adjacency matrix."""
    index = {node_id: i for i, node_id in enumerate(node_ids)}
    minimum: dict[tuple[int, int], float] = {}
    for source, target, weight in arcs:
        pair = (index[source], index[target])
        if pair not in minimum or weight < minimum[pair]:
            minimum[pair] = weight
    if not minimum:
        raise ValueError("Independent route graph contains no directed arcs.")
    rows = [pair[0] for pair in minimum]
    cols = [pair[1] for pair in minimum]
    values = [minimum[pair] for pair in minimum]
    return csr_matrix((values, (rows, cols)), shape=(len(node_ids), len(node_ids)))


def distances_from(
    graph: csr_matrix, node_ids: list[str], source_ids: list[str]
) -> dict[str, np.ndarray]:
    index = {node_id: i for i, node_id in enumerate(node_ids)}
    missing = sorted(set(source_ids) - set(index))
    if missing:
        raise ValueError(f"Route source nodes missing from independent graph: {missing[:10]}")
    unique_sources = list(dict.fromkeys(source_ids))
    values = dijkstra(
        graph,
        directed=True,
        indices=[index[node_id] for node_id in unique_sources],
        return_predecessors=False,
    )
    if values.ndim == 1:
        values = values.reshape(1, -1)
    return {node_id: values[i] for i, node_id in enumerate(unique_sources)}


def distance_matches(expected: Any, actual: float) -> bool:
    try:
        expected_value = float(expected)
    except (TypeError, ValueError):
        return math.isinf(actual)
    if math.isnan(expected_value):
        return math.isinf(actual)
    if math.isinf(actual):
        return math.isinf(expected_value)
    return math.isclose(
        expected_value, actual, rel_tol=REL_TOLERANCE, abs_tol=ABS_TOLERANCE_M
    )


def status_for(distance: float) -> str:
    return "unreachable" if math.isinf(float(distance)) else "reachable"


def run_crosscheck(
    roads_path: Path = ROADS,
    results_dir: Path = RESULTS,
    output_dir: Path | None = None,
) -> dict[str, Any]:
    summary_path = results_dir / "analysis_summary.json"
    routes_path = results_dir / "healthcare_route_closure_comparison.csv"
    if not summary_path.is_file() or not routes_path.is_file():
        raise FileNotFoundError(
            "Run scripts/run_savar_n5_network_accessibility.py first to generate "
            "the v4 route package."
        )
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    routes = pd.read_csv(routes_path, dtype={"facility_node": str, "facility_id": str})
    roads = gpd.read_file(roads_path)
    if roads.crs is None:
        raise ValueError("Road source has no CRS.")
    roads = roads.to_crs(CRS)

    target_segment_id = str(summary["target_osm_segment_id"])
    event_node = str(summary["event_segment_nearest_endpoint_node"])
    baseline_arcs, closure_arcs, counts = build_independent_arcs(roads, target_segment_id)
    if len(baseline_arcs) != int(summary["graph_directed_edges_before_closure"]):
        raise AssertionError(
            f"Independent directed arc count {len(baseline_arcs)} does not match "
            f"primary graph count {summary['graph_directed_edges_before_closure']}."
        )
    if len(baseline_arcs) - len(closure_arcs) != int(summary["directed_edges_removed"]):
        raise AssertionError(
            "Independent closure removed-arc count disagrees with primary analysis."
        )
    if counts.get("removed_arcs", 0) != int(summary["directed_edges_removed"]):
        raise AssertionError("Target segment identity or direction differs from primary analysis.")

    facility_nodes = routes["facility_node"].astype(str).tolist()
    node_ids = sorted({node for source, target, _ in baseline_arcs for node in (source, target)})
    if event_node not in node_ids:
        raise AssertionError("Reported-event origin node is absent from the independent graph.")

    baseline_graph = sparse_graph(baseline_arcs, node_ids)
    closure_graph = sparse_graph(closure_arcs, node_ids)
    source_ids = [event_node, *facility_nodes]
    baseline_distances = distances_from(baseline_graph, node_ids, source_ids)
    closure_distances = distances_from(closure_graph, node_ids, source_ids)
    index = {node_id: i for i, node_id in enumerate(node_ids)}

    checks = []
    for row in routes.to_dict(orient="records"):
        facility_id = str(row["facility_id"])
        facility_node = str(row["facility_node"])
        j = index[facility_node]
        expected_actuals = [
            ("event_to_facility_baseline", row["event_to_facility_baseline_distance_m"],
             baseline_distances[event_node][j], row["event_to_facility_baseline_status"]),
            ("event_to_facility_closure", row["event_to_facility_closure_distance_m"],
             closure_distances[event_node][j], row["event_to_facility_closure_status"]),
            ("facility_to_event_baseline", row["facility_to_event_baseline_distance_m"],
             baseline_distances[facility_node][index[event_node]],
             row["facility_to_event_baseline_status"]),
            ("facility_to_event_closure", row["facility_to_event_closure_distance_m"],
             closure_distances[facility_node][index[event_node]],
             row["facility_to_event_closure_status"]),
        ]
        for direction, expected, actual, expected_status in expected_actuals:
            actual_status = status_for(actual)
            checks.append({
                "facility_id": facility_id,
                "facility_node": facility_node,
                "direction": direction,
                "primary_status": str(expected_status),
                "independent_status": actual_status,
                "primary_distance_m": None if pd.isna(expected) else float(expected),
                "independent_distance_m": None if math.isinf(float(actual)) else float(actual),
                "status_match": str(expected_status) == actual_status,
                "distance_match": distance_matches(expected, float(actual)),
            })

    mismatches = [
        item for item in checks
        if not item["status_match"] or not item["distance_match"]
    ]
    route_count = len(routes)
    report = {
        "schema_version": 1,
        "audit_type": "independent_shortest_path_solver_crosscheck",
        "status": "pass" if not mismatches else "fail",
        "primary_solver": "NetworkX MultiDiGraph shortest_path / shortest_path_length",
        "independent_solver": (
            "SciPy sparse.csgraph.dijkstra on independently rebuilt directed adjacency"
        ),
        "study_id": "savar",
        "scenario": "single matched N5 physical OSM segment removed hypothetically",
        "primary_analysis_version": "n5_event_accessibility_v4",
        "road_source": (
            str(roads_path.relative_to(ROOT))
            if roads_path.is_relative_to(ROOT)
            else str(roads_path)
        ),
        "road_source_sha256": hashlib.sha256(roads_path.read_bytes()).hexdigest(),
        "graph_nodes": len(node_ids),
        "primary_graph_nodes": int(summary["graph_nodes"]),
        "independent_directed_arcs": len(baseline_arcs),
        "primary_directed_arcs": int(summary["graph_directed_edges_before_closure"]),
        "independent_closure_arcs_removed": len(baseline_arcs) - len(closure_arcs),
        "primary_closure_arcs_removed": int(summary["directed_edges_removed"]),
        "facility_count": route_count,
        "route_comparisons": len(checks),
        "route_comparisons_passed": len(checks) - len(mismatches),
        "route_mismatches": mismatches,
        "tolerance": {"absolute_m": ABS_TOLERANCE_M, "relative": REL_TOLERANCE},
        "arc_build_diagnostics": counts,
        "limitations": [
            (
                "This independently checks shortest-path computation against the same "
                "OSM road/facility inputs and chosen event/facility snap nodes."
            ),
            (
                "The OSM source, access/direction interpretation, event landmark proxy, "
                "facility inventory, and node snapping are not independently ground-truthed."
            ),
            (
                "Agreement does not validate flood occurrence, water depth, passability, "
                "facility operation, or emergency response time."
            ),
            "The scenario remains a hypothetical removal of one mapped road segment.",
        ],
    }
    destination = output_dir or results_dir / "independent_route_crosscheck"
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "independent_route_crosscheck.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    with (destination / "independent_route_crosscheck.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=list(checks[0]) if checks else [])
        writer.writeheader()
        writer.writerows(checks)
    if mismatches:
        raise AssertionError(
            "Independent solver disagrees with the primary analysis on "
            f"{len(mismatches)} route comparisons."
        )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--roads", type=Path, default=ROADS)
    parser.add_argument("--results", type=Path, default=RESULTS)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    report = run_crosscheck(args.roads, args.results, args.output)
    print(json.dumps({
        "status": report["status"],
        "facility_count": report["facility_count"],
        "route_comparisons": report["route_comparisons"],
        "route_mismatches": len(report["route_mismatches"]),
    }, indent=2))


if __name__ == "__main__":
    main()
