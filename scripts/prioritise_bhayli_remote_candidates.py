
from pathlib import Path
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math

import geopandas as gpd
import pandas as pd
from pyproj import Transformer


ROOT = Path(__file__).resolve().parent.parent

INPUT_CSV = (
    ROOT / "data/processed/bhayli/engineering/"
    "field_investigation_register_v1/"
    "bhayli_field_investigation_register.csv"
)

OUTPUT_DIR = (
    ROOT / "data/processed/bhayli/engineering/"
    "candidate_site_prioritisation_v1"
)

TARGET_CRS = "EPSG:32643"
GROUPING_DISTANCES_M = [15, 30, 60]

ZONE_PRIORITY = {
    "LARGE_100HA_3_OF_4_SCENARIOS": 1,
    "CORE_10HA_ALL_4_SCENARIOS": 2,
    "PERSISTENT_10HA_3_OF_4_SCENARIOS": 3,
}

TRANSFORMER = Transformer.from_crs(
    "EPSG:4326", TARGET_CRS, always_xy=True
)


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def clean(value):
    if pd.isna(value):
        return None
    return str(value).strip()


def unique_values(values):
    result = set()
    for value in values:
        value = clean(value)
        if value and value.lower() not in {"nan", "none"}:
            result.add(value)
    return sorted(result)


def connected_groups(rows, threshold_m):
    """
    Group records only when they share the same OSM road ID
    and their representative points are within the threshold.

    Connected-component clustering is transitive:
    A may connect to C through B.
    """
    parent = list(range(len(rows)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    projected = []
    for row in rows:
        x, y = TRANSFORMER.transform(
            float(row["longitude"]),
            float(row["latitude"])
        )
        projected.append((x, y))

    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            distance = math.hypot(
                projected[i][0] - projected[j][0],
                projected[i][1] - projected[j][1]
            )
            if distance <= threshold_m:
                union(i, j)

    components = defaultdict(list)
    for i, row in enumerate(rows):
        components[find(i)].append(row)

    return list(components.values())


def choose_medoid(group):
    """
    Select an existing source point nearest to all other points.
    This avoids creating a synthetic centroid location.
    """
    points = []

    for row in group:
        x, y = TRANSFORMER.transform(
            float(row["longitude"]),
            float(row["latitude"])
        )
        points.append((x, y))

    best_index = 0
    best_total = float("inf")

    for i, point in enumerate(points):
        total = sum(
            math.hypot(point[0] - other[0], point[1] - other[1])
            for other in points
        )
        if total < best_total:
            best_total = total
            best_index = i

    return group[best_index]


def make_candidate(group, threshold_m):
    representative = choose_medoid(group)

    zone_classes = unique_values(
        row["zone_class"] for row in group
    )

    priority = min(
        ZONE_PRIORITY.get(zone, 99)
        for zone in zone_classes
    )

    site_ids = unique_values(
        row["site_id"] for row in group
    )

    road_ids = unique_values(
        row["osm_road_id"] for row in group
    )

    road_names = unique_values(
        row["road_name"] for row in group
    )

    road_classes = unique_values(
        row["road_class"] for row in group
    )

    healthcare_rows = [
        row for row in group
        if pd.notna(row.get("nearest_healthcare_distance_m"))
    ]

    nearest = None
    if healthcare_rows:
        nearest = min(
            healthcare_rows,
            key=lambda row: float(
                row["nearest_healthcare_distance_m"]
            )
        )

    register_numbers = sorted({
        int(row["register_number"])
        for row in group
        if pd.notna(row["register_number"])
    })

    component_ids = unique_values(
        row["component_id"] for row in group
    )

    road_indices = sorted({
        int(row["road_feature_index"])
        for row in group
        if pd.notna(row["road_feature_index"])
    })

    max_overlap = max(
        float(row["road_length_overlap_m"])
        for row in group
        if pd.notna(row["road_length_overlap_m"])
    )

    # Stable ID based on source records and grouping distance.
    identity = "|".join([
        str(threshold_m),
        *site_ids
    ])
    candidate_hash = hashlib.sha1(
        identity.encode("utf-8")
    ).hexdigest()[:10].upper()

    return {
        "candidate_id": f"BHY-{threshold_m}M-{candidate_hash}",
        "grouping_distance_m": threshold_m,
        "priority_tier": f"P{priority}",
        "priority_rule": (
            "P1: large 100ha corridor evidence; "
            "P2: core 10ha evidence; "
            "P3: persistent 10ha evidence only"
        ),
        "zone_classes": "; ".join(zone_classes),
        "source_record_count": len(group),
        "source_register_numbers": "; ".join(
            map(str, register_numbers)
        ),
        "source_site_ids": "; ".join(site_ids),
        "osm_road_ids": "; ".join(road_ids),
        "road_names": "; ".join(road_names),
        "road_classes": "; ".join(road_classes),
        "road_feature_indices": "; ".join(
            map(str, road_indices)
        ),
        "component_ids": "; ".join(component_ids),
        "maximum_single_overlap_length_m": round(
            max_overlap, 2
        ),
        "longitude": float(representative["longitude"]),
        "latitude": float(representative["latitude"]),
        "nearest_healthcare_name": (
            clean(nearest["nearest_healthcare_name"])
            if nearest else None
        ),
        "nearest_healthcare_osm_id": (
            clean(nearest["nearest_healthcare_osm_id"])
            if nearest else None
        ),
        "nearest_healthcare_category": (
            clean(nearest["nearest_healthcare_category"])
            if nearest else None
        ),
        "nearest_healthcare_distance_m": (
            round(
                float(nearest["nearest_healthcare_distance_m"]),
                1
            ) if nearest else None
        ),
        "healthcare_distance_method": (
            "Minimum source straight-line distance among "
            "grouped representative points"
        ),
        "remote_review_status": "NOT_REVIEWED",
        "field_verification_status": "NOT_AVAILABLE",
        "interpretation": (
            "Spatially consolidated terrain-screening candidate. "
            "Not a confirmed drain, culvert, stream crossing, "
            "flood location or hydraulic bottleneck."
        ),
    }


def main():
    print("\nBhayli Remote Candidate Prioritisation")
    print("=" * 55)

    if not INPUT_CSV.exists():
        raise FileNotFoundError(
            f"Input register not found: {INPUT_CSV}"
        )

    if OUTPUT_DIR.exists():
        raise FileExistsError(
            f"Output folder already exists:\n{OUTPUT_DIR}\n"
            "Nothing was overwritten. Choose a new versioned "
            "output folder before rerunning."
        )

    print("\nReading existing register...")
    df = pd.read_csv(INPUT_CSV)

    required = [
        "register_number",
        "site_id",
        "zone_class",
        "osm_road_id",
        "longitude",
        "latitude",
        "road_length_overlap_m",
        "road_feature_index",
        "component_id",
        "nearest_healthcare_distance_m",
    ]

    missing = [column for column in required if column not in df]
    if missing:
        raise ValueError(
            f"Required CSV columns are missing: {missing}"
        )

    df = df.dropna(
        subset=["longitude", "latitude"]
    ).copy()

    if df.empty:
        raise ValueError("No records have valid coordinates.")

    # Missing OSM IDs are kept separate rather than merged.
    df["_group_key"] = df.apply(
        lambda row: (
            clean(row["osm_road_id"])
            or f"UNIDENTIFIED:{clean(row['site_id'])}"
        ),
        axis=1
    )

    grouped_by_road = {
        key: group.to_dict("records")
        for key, group in df.groupby("_group_key", sort=True)
    }

    print(f"Valid source records: {len(df)}")
    print(f"Distinct OSM/group keys: {len(grouped_by_road)}")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=False)

    summaries = {}

    for threshold in GROUPING_DISTANCES_M:
        print(f"\nClustering at {threshold} metres...")

        candidates = []

        for road_key, rows in grouped_by_road.items():
            components = connected_groups(rows, threshold)

            for component in components:
                candidates.append(
                    make_candidate(component, threshold)
                )

        candidates.sort(
            key=lambda row: (
                row["priority_tier"],
                (
                    row["nearest_healthcare_distance_m"]
                    if row["nearest_healthcare_distance_m"]
                    is not None else float("inf")
                ),
                -row["maximum_single_overlap_length_m"],
                row["candidate_id"],
            )
        )

        for index, candidate in enumerate(candidates, start=1):
            candidate["screening_order"] = index

        output_df = pd.DataFrame(candidates)

        csv_path = OUTPUT_DIR / (
            f"candidate_sites_{threshold}m.csv"
        )
        geojson_path = OUTPUT_DIR / (
            f"candidate_sites_{threshold}m.geojson"
        )

        output_df.to_csv(csv_path, index=False)

        geometry = gpd.points_from_xy(
            output_df["longitude"],
            output_df["latitude"]
        )

        geo_df = gpd.GeoDataFrame(
            output_df,
            geometry=geometry,
            crs="EPSG:4326"
        )

        geo_df.to_file(
            geojson_path,
            driver="GeoJSON"
        )

        tier_counts = (
            output_df["priority_tier"]
            .value_counts()
            .to_dict()
        )

        summaries[str(threshold)] = {
            "grouping_distance_m": threshold,
            "candidate_count": len(output_df),
            "priority_tier_counts": tier_counts,
            "unique_osm_road_ids": int(
                output_df["osm_road_ids"]
                .dropna()
                .nunique()
            ),
            "csv": csv_path.name,
            "geojson": geojson_path.name,
        }

        print(f"  Candidate groups: {len(output_df)}")
        print(f"  Priority tiers: {tier_counts}")

    summary = {
        "project": "WFEO 2027 Challenge 4",
        "study_area": "Bhayli, Vadodara, India",
        "created_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "source_register": str(
            INPUT_CSV.relative_to(ROOT)
        ),
        "source_register_sha256": sha256_file(INPUT_CSV),
        "target_processing_crs": TARGET_CRS,
        "export_crs": "EPSG:4326",
        "source_records_used": len(df),
        "grouping_method": (
            "Connected components of representative points, "
            "grouped only within the same OSM road ID. "
            "Missing OSM IDs remain separate."
        ),
        "grouping_sensitivity": summaries,
        "primary_interpretation": (
            "The 30m output is the working consolidation "
            "scenario. The 15m and 60m outputs show sensitivity "
            "to the selected grouping distance."
        ),
        "priority_method": (
            "P1: any large 100ha / 3-of-4 scenario evidence; "
            "P2: any core 10ha / all-4 scenario evidence; "
            "P3: persistent 10ha / 3-of-4 evidence only. "
            "Healthcare proximity is shown as context, not "
            "used as a hazard score."
        ),
        "limitations": [
            "Grouping distance is an analytical assumption, "
            "not a surveyed site boundary.",
            "Connected-component clustering is transitive.",
            "Different OSM road IDs are never merged.",
            "A candidate point is an existing representative "
            "coordinate from the source register, not a surveyed "
            "drainage structure location.",
            "Healthcare distances are straight-line distances, "
            "not network travel distances.",
            "Terrain-derived corridors do not establish observed "
            "flooding, discharge, culvert presence or capacity.",
            "No remote imagery interpretation has yet been "
            "performed by this script.",
            "Priority tiers are investigation order, not "
            "validated flood-risk rankings."
        ]
    }

    summary_path = OUTPUT_DIR / "prioritisation_summary.json"
    summary_path.write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8"
    )

    print("\nSUCCESS")
    print("=" * 55)
    print(f"Output: {OUTPUT_DIR}")
    print("Created:")
    for path in sorted(OUTPUT_DIR.iterdir()):
        print(f"  {path.name}")

    print("\nUse the 30m CSV and GeoJSON as the primary working set.")
    print("Compare 15m and 60m outputs before fixing the shortlist.")
    print("\nNo source files were modified.")


if __name__ == "__main__":
    main()
