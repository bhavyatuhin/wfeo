from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path
from statistics import median
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.network.disruption import run_scenario  # noqa: E402

DATA_DIR = ROOT / "data"
OUTPUT_DIR = (
    ROOT / "data/processed/bhayli/engineering/ford_network_accessibility_v2"
)
# Export uses the same run_scenario implementation as the FastAPI endpoint.
INPUTS = {
    "roads": ROOT / "data/processed/bhayli/transport_network/bhayli_roads_buffer_2km.geojson",
    "facilities": ROOT / "data/processed/bhayli/essential_facilities/bhayli_healthcare_facilities_buffer_2km.geojson",
    "origin": ROOT / "data/processed/bhayli/engineering/ford_service_access_screening_v1/ford_crossing_point.geojson",
    "network_inventory": ROOT / "data/processed/bhayli/transport_network/bhayli_osm_buffer_2km_inventory.json",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def detour_extremes(routes: list[dict[str, Any]], direction: str) -> dict[str, float | int | None]:
    values = [
        float(row[f"{direction}_detour_m"])
        for row in routes
        if row.get(f"{direction}_detour_m") is not None
        and float(row[f"{direction}_detour_m"]) > 0.01
    ]
    if not values:
        return {
            "affected_route_count": 0,
            "minimum_detour_m": None,
            "median_detour_m": None,
            "maximum_detour_m": None,
        }
    return {
        "affected_route_count": len(values),
        "minimum_detour_m": min(values),
        "median_detour_m": median(values),
        "maximum_detour_m": max(values),
    }


def main() -> None:
    if OUTPUT_DIR.exists():
        raise FileExistsError(f"Refusing to overwrite existing output: {OUTPUT_DIR}")
    missing = [str(path) for path in INPUTS.values() if not path.is_file()]
    if missing:
        raise FileNotFoundError(f"Missing validated Bhayli scenario inputs: {missing}")

    result = run_scenario("bhayli_ford", data_dir=DATA_DIR)
    if result["facility_count"] < 12:
        raise RuntimeError("Buffered scenario unexpectedly has fewer than 12 healthcare features.")
    if result["graph"]["nodes_spread_over_1m"] != 0:
        raise RuntimeError("Buffered scenario graph has unresolved node coordinate discrepancies.")
    if result["closure"]["physical_segments_removed"] < 1:
        raise RuntimeError("Configured ford way was not removed from the buffered graph.")

    OUTPUT_DIR.mkdir(parents=True)
    (OUTPUT_DIR / "scenario_result.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )

    facility_snap_distances = [
        float(row["facility_snap_distance_m"])
        for row in result["routes"]
        if row.get("facility_snap_distance_m") is not None
    ]
    summary = {
        "scenario_id": result["scenario_id"],
        "scenario_name": result["scenario_name"],
        "study_id": result["study_id"],
        "generated_utc": result["generated_utc"],
        "scenario_assumption": result["scenario_assumption"],
        "origin": result["origin"],
        "closure": result["closure"],
        "graph": result["graph"],
        "facility_count": result["facility_count"],
        "directions": result["directions"],
        "detour_extremes": {
            direction: detour_extremes(result["routes"], direction)
            for direction in ("origin_to_facility", "facility_to_origin")
        },
        "facility_snap_distance_m": {
            "minimum": min(facility_snap_distances) if facility_snap_distances else None,
            "median": median(facility_snap_distances) if facility_snap_distances else None,
            "maximum": max(facility_snap_distances) if facility_snap_distances else None,
        },
        "input_paths": result["input_paths"],
        "limitations": result["limitations"],
        "interpretation": (
            "Recomputed network-distance stress test using a 2 km buffered OSM road graph "
            "with full, un-clipped road segments and mapped healthcare/emergency features. "
            "The ford closure is hypothetical; no flood depth, observed closure, travel time, "
            "facility capacity or field-verified access is inferred."
        ),
    }
    (OUTPUT_DIR / "analysis_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )

    route_rows = result["routes"]
    fieldnames = list(dict.fromkeys(key for row in route_rows for key in row))
    with (OUTPUT_DIR / "healthcare_route_closure_comparison.csv").open(
        "w", newline="", encoding="utf-8"
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(route_rows)

    metadata = {
        "source": "R-ACCESS network disruption engine",
        "script": "scripts/export_bhayli_ford_scenario_v2.py",
        "scenario_config": "backend/app/network/scenarios.py",
        "processed_utc": result["generated_utc"],
        "input_sha256": {
            key: sha256_file(path) for key, path in INPUTS.items()
        },
        "network_buffer_m": 2000,
        "road_geometry_policy": (
            "Full OSM road segments retained; no clipping at the project boundary."
        ),
        "healthcare_feature_count": result["facility_count"],
        "source_license": "OpenStreetMap ODbL 1.0",
        "attribution": "© OpenStreetMap contributors",
    }
    (OUTPUT_DIR / "analysis_metadata.json").write_text(
        json.dumps(metadata, indent=2), encoding="utf-8"
    )

    print(json.dumps({
        "facility_count": summary["facility_count"],
        "graph_nodes": summary["graph"]["nodes"],
        "graph_node_spread_over_1m": summary["graph"]["nodes_spread_over_1m"],
        "closure_segments_removed": summary["closure"]["physical_segments_removed"],
        "origin_to_facility": summary["directions"]["origin_to_facility"],
        "facility_to_origin": summary["directions"]["facility_to_origin"],
        "outputs": str(OUTPUT_DIR.relative_to(ROOT)),
    }, indent=2))


if __name__ == "__main__":
    main()
