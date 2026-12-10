from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

import geopandas as gpd
from shapely.geometry import LineString, Point

SCRIPT = Path(__file__).resolve().parents[1] / "audit_bhayli_drainage_topology.py"
SPEC = importlib.util.spec_from_file_location("audit_bhayli_drainage_topology", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class BhayliDrainageTopologyTests(unittest.TestCase):
    def test_exact_waterway_intersection_is_map_topology_not_hydraulic_link(self):
        waterways = gpd.GeoDataFrame(
            {"id": [1, 2], "osm_type": ["way", "way"], "waterway": ["canal", "canal"]},
            geometry=[
                LineString([(0, 0), (10, 0)]),
                LineString([(5, -5), (5, 5)]),
            ],
            crs="EPSG:32643",
        )
        result = MODULE.build_waterway_topology(waterways)
        self.assertEqual(len(result), 1)
        self.assertTrue(bool(result.iloc[0]["geometry_intersects"]))
        self.assertEqual(
            result.iloc[0]["topology_evidence_class"],
            "mapped_geometry_intersection",
        )
        self.assertEqual(
            result.iloc[0]["hydraulic_connectivity_status"], "UNKNOWN"
        )

    def test_nearby_waterway_gap_is_not_connected(self):
        waterways = gpd.GeoDataFrame(
            {"id": [1, 2], "osm_type": ["way", "way"], "waterway": ["canal", "canal"]},
            geometry=[
                LineString([(0, 0), (10, 0)]),
                LineString([(10.25, 0), (20, 0)]),
            ],
            crs="EPSG:32643",
        )
        result = MODULE.build_waterway_topology(waterways)
        self.assertEqual(len(result), 1)
        self.assertFalse(bool(result.iloc[0]["geometry_intersects"]))
        self.assertEqual(
            result.iloc[0]["topology_evidence_class"],
            "nearby_geometry_gap_not_connected",
        )

    def test_road_waterway_intersection_and_proximity_are_distinguished(self):
        roads = gpd.GeoDataFrame(
            {
                "id": [10, 11],
                "osm_type": ["way", "way"],
                "u": [1, 2],
                "v": [3, 4],
                "highway": ["residential", "service"],
                "bridge": [None, None],
                "tunnel": [None, None],
                "layer": [None, None],
            },
            geometry=[
                LineString([(5, -5), (5, 5)]),
                LineString([(20, 5), (20, 6)]),
            ],
            crs="EPSG:32643",
        )
        waterways = gpd.GeoDataFrame(
            {"id": [20], "osm_type": ["way"], "waterway": ["canal"]},
            geometry=[LineString([(0, 0), (10, 0)])],
            crs="EPSG:32643",
        )
        candidates = gpd.GeoDataFrame(
            {"candidate_id": ["BHY-TEST"]},
            geometry=[Point(0, 0)],
            crs="EPSG:32643",
        )
        rows, points = MODULE.build_road_crossings(roads, waterways, candidates)
        self.assertEqual(len(rows), 2)
        self.assertTrue(bool(rows.iloc[0]["geometry_intersects"]))
        self.assertFalse(bool(rows.iloc[1]["geometry_intersects"]))
        self.assertEqual(
            rows.iloc[1]["crossing_evidence_class"],
            "nearby_geometry_only_not_intersecting",
        )
        self.assertEqual(
            rows.iloc[0]["physical_crossing_status"], "UNKNOWN"
        )
        self.assertEqual(len(points), 2)

    def test_p1_summary_does_not_promote_unverified_crossing(self):
        candidates = gpd.GeoDataFrame(
            {"candidate_id": ["BHY-TEST"], "osm_road_ids": ["way:1"]},
            geometry=[Point(0, 0)],
            crs="EPSG:32643",
        )
        waterways = gpd.GeoDataFrame(
            {"id": [2], "osm_type": ["way"], "waterway": ["canal"]},
            geometry=[LineString([(100, 0), (200, 0)])],
            crs="EPSG:32643",
        )
        roads = gpd.GeoDataFrame(
            {
                "id": [3],
                "osm_type": ["way"],
                "u": [1],
                "v": [2],
                "highway": ["residential"],
                "bridge": [None],
                "tunnel": [None],
                "layer": [None],
            },
            geometry=[LineString([(150, -5), (150, 5)])],
            crs="EPSG:32643",
        )
        crossings, points = MODULE.build_road_crossings(
            roads, waterways, candidates
        )
        result = MODULE.build_p1_summary(
            candidates, crossings, points, waterways
        )
        self.assertEqual(result.iloc[0]["candidate_id"], "BHY-TEST")
        self.assertEqual(
            result.iloc[0]["physical_crossing_status"], "UNKNOWN"
        )
        self.assertEqual(
            result.iloc[0]["hydraulic_connectivity_status"], "UNKNOWN"
        )
        self.assertEqual(
            result.iloc[0]["field_verification_status"], "NOT_SURVEYED"
        )
        self.assertAlmostEqual(
            result.iloc[0]["nearest_road_waterway_investigation_record_distance_m"],
            150.0,
        )
        self.assertAlmostEqual(
            result.iloc[0]["nearest_exact_mapped_crossing_distance_m"], 150.0
        )
        self.assertEqual(
            result.iloc[0]["exact_mapped_crossings_within_500m"], 1
        )
        self.assertEqual(
            result.iloc[0]["crossing_evidence_status"],
            "EXACT_MAPPED_CROSSING_WITHIN_500M_REQUIRES_FIELD_CHECK",
        )

        far_candidate = gpd.GeoDataFrame(
            {
                "candidate_id": ["BHY-TEST-FAR"],
                "osm_road_ids": ["way:2"],
            },
            geometry=[Point(1000, 0)],
            crs="EPSG:32643",
        )
        far_result = MODULE.build_p1_summary(
            far_candidate, crossings, points, waterways
        )
        self.assertEqual(
            far_result.iloc[0]["exact_mapped_crossings_within_500m"], 0
        )
        self.assertEqual(
            far_result.iloc[0]["crossing_evidence_status"],
            "NO_EXACT_MAPPED_CROSSING_WITHIN_500M",
        )
        self.assertAlmostEqual(
            far_result.iloc[0]["nearest_exact_mapped_crossing_distance_m"],
            850.0,
        )

    def test_runner_entrypoint_is_importable(self):
        runner_path = (
            Path(__file__).resolve().parents[1]
            / "run_bhayli_drainage_topology_audit.py"
        )
        sys.path.insert(0, str(runner_path.parent))
        runner_spec = importlib.util.spec_from_file_location(
            "run_bhayli_drainage_topology_audit", runner_path
        )
        runner = importlib.util.module_from_spec(runner_spec)
        assert runner_spec and runner_spec.loader
        runner_spec.loader.exec_module(runner)
        self.assertTrue(callable(runner.run_audit))


if __name__ == "__main__":
    unittest.main()
