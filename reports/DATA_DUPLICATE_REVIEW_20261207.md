# Exact duplicate data review

**Audit date:** 2026-12-07  
**Method:** SHA-256 hashes calculated from hydrated working-tree bytes by the full-data inventory workflow.  
**Scope:** exact byte-identical files inside the tracked data tree. ZIP member-content duplication has not yet been assessed.

The latest strict inventory found **8 exact duplicate groups covering 17 file paths** (9 redundant copies beyond one copy per hash). No files were deleted.

| Group | Size | Exact duplicate paths | Interpretation |
|---|---:|---|---|
| 1 | 3,679,378 B | data/processed/bhayli/engineering/dem_mosaic_15km_v1/bhayli_dem_mosaic_30m_utm.tif; data/processed/bhayli/engineering/drainage_catchment_15km_mosaic_v1/dem_utm_30m.tif | Exact DEM copy reused in two pipeline folders |
| 2 | 3,236 B | data/processed/bhayli/engineering/candidate_catchment_delineation_v1/scenario_metrics.csv; data/processed/bhayli/engineering/candidate_catchment_delineation_v2/scenario_metrics.csv | Same scenario metrics |
| 3 | 27,377 B | data/processed/savar/network_resilience/n5_event_accessibility_v1/healthcare_route_closure_comparison.csv; data/processed/savar/network_resilience/n5_event_accessibility_v2/healthcare_route_closure_comparison.csv | Same route comparison rows; v2 improves date/QA metadata in the separate summary and metadata files |
| 4 | 1,382 B | data/processed/bhayli/engineering/candidate_catchment_delineation_v1/scenario_comparison.csv; data/processed/bhayli/engineering/candidate_catchment_delineation_v2/scenario_comparison.csv | Same scenario comparison table |
| 5 | 45 B | data/processed/bhayli/hydrology_robustness/transport_evidence/roads_mapped_waterway_intersections.geojson; data/processed/bhayli/hydrology_robustness/transport_evidence/roads_stable_100ha.geojson; data/processed/bhayli/hydrology_robustness/transport_evidence/roads_within_30m_mapped_waterways.geojson | Three empty GeoJSON FeatureCollections; distinct zero-result queries |
| 6 | 3,405 B | data/processed/bhayli/engineering/idf_design_rainfall_v1/idf_source_input_as_provided.csv; data/raw/bhayli/idf_iitm_portal_capture/historical_idf_combined.csv | Processed path is byte-identical to the raw capture |
| 7 | 3,811 B | data/processed/bhayli/engineering/candidate_catchment_delineation_v1/candidate_outlets_by_scenario.geojson; data/processed/bhayli/engineering/candidate_catchment_delineation_v2/candidate_outlets_by_scenario.geojson | Same outlet points |
| 8 | 177,187 B | data/processed/bhayli/engineering/candidate_catchment_delineation_v1/candidate_catchments_by_scenario.geojson; data/processed/bhayli/engineering/candidate_catchment_delineation_v2/candidate_catchments_by_scenario.geojson | Same catchment polygons; v2 adds a separate candidate-overlap output and richer summary |

## Hash evidence

| Group | SHA-256 |
|---|---|
| DEM mosaic copies | 265a5adac34acc0045e4ce770c5deaa6bebe10e39679e62523e8dbb53309cf31 |
| Bhayli scenario metrics v1/v2 | 4a213dafe84f6f41613ffb2005c6892b4e1147a2b402eb6dd44dc825e780e6e7 |
| Savar route CSV v1/v2 | 5f1690aa1a7ef8d1ff904cdd79b4cb402da6fd5b92216a542a50600d900ed193 |
| Bhayli scenario comparison v1/v2 | 660b86abb6c16697b5e705731bf86a01c25847331ab2a41a58a6c39da445920e |
| Empty GeoJSON outputs | 7d09e532fc380630caac6b4b1b5174a7a9f7a308f6544bcb79eefb97b1e12306 |
| IDF raw/processed copy | 99f0c7559abef61473cf65217e26867313dbf37d2ff689bb9e1ddd50770cad81 |
| Bhayli outlet points v1/v2 | 9ba5ad784f9016bce273365ba7c672c4ca58b670e9c11f06e0c29faa2d52eef5 |
| Bhayli catchment polygons v1/v2 | f0355171ddaa6ebcc716567a196ad0f1b4e6ed545c65fe10492afd477615f426 |

## Recommendations

1. **Keep v1 and v2 Bhayli run directories as historical records.** The v2 summary contains an additional cross-candidate overlap audit; identical geometry/table files do not justify deleting either run before scripts and references are checked.
2. **Keep Savar v1 and v2 summaries/metadata separate.** The route CSV is byte-identical because the v2 correction affected date formatting and QA summary fields, not the route rows. A future shared route table may be referenced by both run manifests, but do not remove either version now.
3. **Use one canonical DEM path in future scripts.** The drainage-catchment workflow can reference the canonical 15 km mosaic rather than copying it into another folder. Preserve the current copy until its producing script and manifests are checked.
4. **Keep the raw IDF capture as the source of truth.** If the processed path is only a byte-for-byte copy, change future scripts to reference the raw file and document the compatibility path; do not delete it until references are audited.
5. **Retain the empty GeoJSON outputs or consolidate only after checking API/catalogue references.** An empty result is still evidence that a query returned zero features; the filenames should not be conflated.
6. **Inspect ZIP member lists and hashes before removing archives.** The current exact-file scan does not prove that archives contain duplicate extracted data.

No files were removed or renamed in this review.
