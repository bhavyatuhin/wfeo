# Data inventory and Git LFS integrity report

- Generated (UTC): 2026-12-07T18:42:43.652961+00:00
- Repository commit: d5f2f6baffbdc5416059ac09b30694c399b7fd42
- Tracked data files: **303**
- Git LFS tracked files: **140**
- LFS objects verified: **140**
- LFS pointers not hydrated: **0**
- LFS hash mismatches: **0**
- LFS size mismatches: **0**
- Missing from working tree: **0**
- Strict verification: **PASS**

## Files by area

| Area | Tracked files |
|---|---:|
| boundaries | 3 |
| interim | 1 |
| other | 4 |
| processed | 273 |
| raw | 22 |

## Status counts

| Status | Files |
|---|---:|
| verified_lfs | 140 |
| verified_non_lfs | 163 |

## Exact duplicate files

- SHA-256 `265a5adac34acc0045e4ce770c5deaa6bebe10e39679e62523e8dbb53309cf31` (3679378 bytes):
  - `data/processed/bhayli/engineering/dem_mosaic_15km_v1/bhayli_dem_mosaic_30m_utm.tif`
  - `data/processed/bhayli/engineering/drainage_catchment_15km_mosaic_v1/dem_utm_30m.tif`
- SHA-256 `4a213dafe84f6f41613ffb2005c6892b4e1147a2b402eb6dd44dc825e780e6e7` (3236 bytes):
  - `data/processed/bhayli/engineering/candidate_catchment_delineation_v1/scenario_metrics.csv`
  - `data/processed/bhayli/engineering/candidate_catchment_delineation_v2/scenario_metrics.csv`
- SHA-256 `5f1690aa1a7ef8d1ff904cdd79b4cb402da6fd5b92216a542a50600d900ed193` (27377 bytes):
  - `data/processed/savar/network_resilience/n5_event_accessibility_v1/healthcare_route_closure_comparison.csv`
  - `data/processed/savar/network_resilience/n5_event_accessibility_v2/healthcare_route_closure_comparison.csv`
- SHA-256 `660b86abb6c16697b5e705731bf86a01c25847331ab2a41a58a6c39da445920e` (1382 bytes):
  - `data/processed/bhayli/engineering/candidate_catchment_delineation_v1/scenario_comparison.csv`
  - `data/processed/bhayli/engineering/candidate_catchment_delineation_v2/scenario_comparison.csv`
- SHA-256 `7d09e532fc380630caac6b4b1b5174a7a9f7a308f6544bcb79eefb97b1e12306` (45 bytes):
  - `data/processed/bhayli/hydrology_robustness/transport_evidence/roads_mapped_waterway_intersections.geojson`
  - `data/processed/bhayli/hydrology_robustness/transport_evidence/roads_stable_100ha.geojson`
  - `data/processed/bhayli/hydrology_robustness/transport_evidence/roads_within_30m_mapped_waterways.geojson`
- SHA-256 `99f0c7559abef61473cf65217e26867313dbf37d2ff689bb9e1ddd50770cad81` (3405 bytes):
  - `data/processed/bhayli/engineering/idf_design_rainfall_v1/idf_source_input_as_provided.csv`
  - `data/raw/bhayli/idf_iitm_portal_capture/historical_idf_combined.csv`
- SHA-256 `9ba5ad784f9016bce273365ba7c672c4ca58b670e9c11f06e0c29faa2d52eef5` (3811 bytes):
  - `data/processed/bhayli/engineering/candidate_catchment_delineation_v1/candidate_outlets_by_scenario.geojson`
  - `data/processed/bhayli/engineering/candidate_catchment_delineation_v2/candidate_outlets_by_scenario.geojson`
- SHA-256 `f0355171ddaa6ebcc716567a196ad0f1b4e6ed545c65fe10492afd477615f426` (177187 bytes):
  - `data/processed/bhayli/engineering/candidate_catchment_delineation_v1/candidate_catchments_by_scenario.geojson`
  - `data/processed/bhayli/engineering/candidate_catchment_delineation_v2/candidate_catchments_by_scenario.geojson`

The CSV contains one row per tracked data file. LFS hashes are compared with the pointer in the audited Git commit. Local hashes are calculated from hydrated bytes.
Pointer stubs are reported as not hydrated, never as verified.
