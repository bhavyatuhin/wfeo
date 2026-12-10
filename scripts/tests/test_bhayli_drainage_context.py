from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.geometry import LineString, Point, box

SCRIPT = Path(__file__).resolve().parents[1] / "extract_bhayli_drainage_context.py"
sys.path.insert(0, str(SCRIPT.parent))
SPEC = importlib.util.spec_from_file_location("extract_bhayli_drainage_context", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class BhayliDrainageContextTests(unittest.TestCase):
    def test_context_filter_preserves_full_intersecting_geometry(self) -> None:
        frame = gpd.GeoDataFrame(
            {"id": [1, 2]},
            geometry=[
                LineString([(-1, 5), (11, 5)]),
                LineString([(20, 20), (30, 30)]),
            ],
            crs="EPSG:32643",
        )
        retained = MODULE.retain_intersecting_context(frame, box(0, 0, 10, 10))
        self.assertEqual(len(retained), 1)
        self.assertEqual(retained.iloc[0].geometry.length, 12.0)
        self.assertEqual(retained.iloc[0]["id"], 1)

    def test_candidate_proximity_does_not_infer_missing_drainage(self) -> None:
        candidates = gpd.GeoDataFrame(
            {
                "candidate_id": ["BHY-TEST"],
                "osm_road_ids": ["way:1"],
                "priority_tier": ["P1"],
            },
            geometry=[Point(0, 0)],
            crs="EPSG:32643",
        )
        empty = gpd.GeoDataFrame(geometry=[], crs="EPSG:32643")
        result = MODULE.build_candidate_proximity(
            candidates, empty, empty, empty
        )
        self.assertEqual(len(result), 1)
        self.assertEqual(
            result.iloc[0]["evidence_class"], "osm_mapped_context_only"
        )
        self.assertEqual(
            result.iloc[0]["field_verification_status"], "NOT_SURVEYED"
        )
        self.assertEqual(
            result.iloc[0]["hydraulic_connectivity_status"], "UNKNOWN"
        )
        self.assertTrue(
            pd.isna(
                result.iloc[0]["nearest_explicit_drainage_distance_m"]
            )
        )

    def test_explicit_drainage_priority_retains_unknown_physical_properties(self) -> None:
        drainage = gpd.GeoDataFrame(
            {
                "osm_type": ["way"],
                "id": [123],
                "drainage_candidate_type": ["mapped_open_drain_or_ditch"],
                "drainage_evidence_tags": ["waterway=drain"],
            },
            geometry=[LineString([(1, 0), (2, 0)])],
            crs="EPSG:32643",
        )
        candidates = gpd.GeoDataFrame(
            {"candidate_id": ["BHY-TEST"]},
            geometry=[Point(0, 0)],
            crs="EPSG:32643",
        )
        result = MODULE.build_field_priority(drainage, candidates)
        self.assertEqual(result.iloc[0]["osm_ref"], "way:123")
        self.assertEqual(
            result.iloc[0]["field_verification_status"], "NOT_SURVEYED"
        )
        self.assertEqual(result.iloc[0]["dimensions_status"], "UNKNOWN")
        self.assertEqual(result.iloc[0]["capacity_status"], "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
