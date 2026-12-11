# WFEO 2027 · Challenge 4 — Transport Resilience Research Platform

An evidence-led geospatial engineering project for the WFEO 2027 Sustainable Transport Engineering Challenge, Challenge 4: Resilient Urban and Territorial Transport Systems.

The project investigates how water-related disruption could affect road connectivity and access to essential services in two independent study areas:

1. **Savar, Bangladesh**
2. **Bhayli, Vadodara, India**

The case studies remain separate. Their boundaries, coordinate reference systems, source data, assumptions and results are not merged into a single score.

## Research question

> When flooding or waterlogging occurs, which transport links may be vulnerable, and how could disruption affect access to essential services?

The platform combines mapped transport and facility context, terrain and hydrology-derived screening, rainfall-source evaluation, and explicitly hypothetical network-disruption scenarios. It exposes evidence, provenance, assumptions and limitations rather than presenting proxy indicators as confirmed flood observations.

## Current research status

**Research data and first engineering analyses are now in the repository.** The two working study boundaries are project-defined circular areas of approximately 14 km² each. They are not official administrative boundaries and remain subject to visual and geographic validation.

Available work includes:
- OpenStreetMap regional extracts and mapped road/facility context.
- Copernicus DEM terrain inputs and derived terrain/hydrology rasters.
- ESA WorldCover 2021 land-cover input for Bhayli.
- Savar and Bhayli terrain/hydrology screening and sensitivity outputs.
- Bhayli candidate road-investigation zones and candidate-site prioritisation at multiple grouping distances.
- Bhayli mapped-ford evidence review and a hypothetical network-closure accessibility comparison.
- A reproducible Savar N5 event-location network stress test and a revision-4 WorldPop population-weighted network-distance analysis for the exact 111.083 m hypothetical segment closure. The latter finds no newly unreachable population, a longer nearest-pharmacy route for ~518.5 population-weighted people, and no change to nearest hospital/clinic routes; it is not an observed flood-impact estimate.
- Official BWDB SW69 tidal Dhaleswari gauge station metadata, mapped as river-stage context in Savar; a specific request for October 2023 readings and datum/quality metadata is prepared, but observations are not yet acquired.
- Recent 2026 area-level Bhayli waterlogging reports, kept separate from georeferenced event evidence.
- Explicit-tag OSM drainage-candidate extraction: 2 candidates inside the Savar boundary and 13 in the 2 km buffered context, with a proximity-ranked field register; these are not a municipal inventory. A Savar-specific field-validation protocol and blank survey templates are committed.
- Savar hourly ECMWF IFS rainfall context for 1–10 October 2023 (one ~9 km grid cell for all five nominal sample points), an ASF Sentinel-1 catalogue of 11 covering scenes and two pre/post pair candidates, plus rainfall station quality audits and a regional IIT Madras IDF portal capture for Bhayli.
- A full LFS SHA-256 integrity audit and generated data inventory.
- Browser-level end-to-end verification for both study areas: committed road/facility/exposure/population data loading, progressive flood-stress screening, multi-link closure recomputation, facility accessibility impacts, and scenario JSON / facility CSV downloads. See `frontend/e2e/verify-flow.mjs` and the CI workflow.
- Relative localized, moderate and widespread runoff-stress presets based on stable/sensitivity-tested flow-corridor overlap. These are transparent hypothetical network stress tests, not calibrated flood depths or observed road closures.
- Continuous standing-water depth-to-speed screening using the published Pregnolato et al. (2017) function, minimum-travel-time route recalculation, and depth/passability provenance in schema-v3 exports. This is a literature-transferred function, **not locally calibrated** for Savar or Bhayli; depth values are scenario assumptions, flow velocity is not modelled, and rainfall is not converted directly to road depth. See [docs/DEPTH_DISRUPTION_MODEL.md](docs/DEPTH_DISRUPTION_MODEL.md).

**Important evidence boundary:** no case-study-specific Sentinel-1/GFM flood extent has yet been archived and independently validated for either historical event. The web map now offers the external Copernicus Global Flood Monitoring (GFM) Observed Flood Extent WMS-T as a date-selectable satellite layer; availability is date- and acquisition-dependent, and a transparent layer is not evidence that flooding did not occur. GFM's own exclusion and quality layers matter in urban and vegetated settings. Terrain-derived flow accumulation, mapped waterways, candidate corridors and hypothetical closures remain screening evidence, not proof of local inundation, road flooding, culvert failure or actual road closure. The Gujarat telemetry rainfall series has documented quality and coverage problems and is not accepted as design rainfall. The IDF capture is regional context, not a site-calibrated rainfall model.

See [docs/RESEARCH_STATUS.md](docs/RESEARCH_STATUS.md) for overall status and [reports/SAVAR_A1_DRAINAGE_GAP_REMEDIATION_20261208.md](reports/SAVAR_A1_DRAINAGE_GAP_REMEDIATION_20261208.md) for the executed Savar A1 work, quantitative results and remaining external validation blockers.



## Competition submission direction

The submission sprint is governed by [SUBMISSION_EXECUTION_PLAN.md](SUBMISSION_EXECUTION_PLAN.md). The system design is in [docs/TECHNICAL_DESIGN.md](docs/TECHNICAL_DESIGN.md), the feasibility and indicative cost study is in [docs/FEASIBILITY_STUDY.md](docs/FEASIBILITY_STUDY.md), and the English submission draft and BOM are in [submission/](submission/). The proposed engineering solution is **R-ACCESS — Resilient Access Continuity and Early-warning Support System**: evidence-led corridor screening, local water-level monitoring, human-verified incident handling, alternate-route analysis and recovery workflows.

The existing repository is a strong research/platform foundation, not yet a complete competition submission. The current evidence supports terrain-derived screening and hypothetical network stress tests; it does **not** establish observed flooding, validated catchments, deployed sensors or calibrated flood forecasts. The plan maps every work package to WFEO's judging criteria and required technical design, feasibility study and prototype.

## Platform

- **Backend:** Python, FastAPI, GeoPandas/Rasterio and NetworkX.
- **Frontend:** React, TypeScript, Vite and Leaflet.
- **Data:** GeoJSON, CSV, GeoTIFF and OSM PBF; large binary assets are versioned with Git LFS.
- **Evidence classes:** context, environmental susceptibility and simulated disruption remain distinct from observed flood evidence.

The current web interface supports study-area discovery, mapped context layers (including the BWDB SW69 station in Savar), a date-selectable Copernicus GFM Sentinel-1 observed-flood WMS layer, map inspection, measurement tools, basemap selection, dataset-integrity reporting and the R-ACCESS Operations workflow. The Network Analysis workspace loads committed road, facility, exposure and population datasets and recalculates selected-link closures, alternate routes, facility impacts and population-weighted access in the browser. The FastAPI service exposes server-side scenario-list and recomputation endpoints. From the Operations workspace, an operator can explicitly run the committed Savar N5 or Bhayli ford scenario through that API; the panel displays returned graph diagnostics, bidirectional facility reachability, detour counts and scenario limitations, and reports unavailable services or inputs without substituting archived results. This backend action is a reproducible, preconfigured single-link stress test, not an arbitrary live road-closure editor. The adjacent incident-workflow demonstration still uses synthetic readings and a session-only log, not live sensors or persistent operational records. Terrain-derived flow-concentration corridors and intersecting road-screening features are exposed as environmental-susceptibility layers, clearly distinguished from satellite-observed flood detections and media-reported event context. Synthetic water-level inputs remain isolated demo controls: they are not live sensors, calibrated thresholds, flood forecasts or authority-grade road-status decisions.

## Read first

| File | Purpose |
|---|---|
| [docs/RESEARCH_STATUS.md](docs/RESEARCH_STATUS.md) | Current datasets, results, caveats and next research priorities |\n| [docs/ADMINISTRATIVE_POPULATION_BENCHMARK.md](docs/ADMINISTRATIVE_POPULATION_BENCHMARK.md) | Official BBS/Census India population benchmark protocol and reproducible WorldPop zonal comparison |
| [docs/DGHS_SAVAR_FACILITY_AGGREGATE_AUDIT.md](docs/DGHS_SAVAR_FACILITY_AGGREGATE_AUDIT.md) | Dated official DGHS Savar facility-type aggregate and spatial-validation limits |
| [docs/DGHS_OSM_FACILITY_RECONCILIATION.md](docs/DGHS_OSM_FACILITY_RECONCILIATION.md) | Conservative DGHS-to-OSM candidate matching; manual review only |
| [docs/HEALTHCARE_SERVICE_TAXONOMY.md](docs/HEALTHCARE_SERVICE_TAXONOMY.md) | Shared OSM healthcare service categories and service-specific access metrics |
| [docs/DATA_GAP_ASSESSMENT_20261207.md](docs/DATA_GAP_ASSESSMENT_20261207.md) | Challenge-aligned data gaps, authoritative source leads and engineering work packages |
| [docs/FIELD_SURVEY_PROTOCOL.md](docs/FIELD_SURVEY_PROTOCOL.md) | Safe, repeatable drainage, road-crossing and flood-event field evidence collection |
| [docs/NETWORK_DISRUPTION_ENGINE.md](docs/NETWORK_DISRUPTION_ENGINE.md) | Recomputed backend road-closure scenarios, API endpoints and limitations |
| [Savar A1 remediation report](reports/SAVAR_A1_DRAINAGE_GAP_REMEDIATION_20261208.md) | Executed Savar drainage, rainfall, Sentinel-1 catalogue and population-weighted access work; remaining evidence gaps |
| [Savar A1 pipeline manifest](data/manifests/savar_a1_pipeline_status.json) | Workflow run IDs, current network/population metrics, generated outputs and evidence limitations |
| [Savar field-validation protocol](docs/SAVAR_A1_FIELD_VALIDATION_PROTOCOL.md) | Field-ready drainage, road-passability and flood-incident observation protocol |
| [BWDB SW69 data request](docs/requests/BWDB_SW69_DATA_REQUEST.md) | Prepared request for historical river-stage observations and required metadata |
| [Road observation and calibration protocol](docs/FLOOD_OBSERVATION_CALIBRATION.md) | Timestamped road-segment observation schema, quality checks and independent calibration gate |
| [Survey of Bangladesh / NSDI request](docs/requests/SOB_SAVAR_TOPOGRAPHIC_GIS_REQUEST.md) | Request for Savar topographic GIS sheets and nearby MSL vertical-control points |
| [reports/data_audit/data_inventory_report.md](reports/data_audit/data_inventory_report.md) | Current tracked-data inventory, LFS verification and exact duplicate report |
| [reports/DATA_DUPLICATE_REVIEW_20261207.md](reports/DATA_DUPLICATE_REVIEW_20261207.md) | Exact duplicate file review; no evidence deleted |
| [Savar N5 v2 analysis](data/processed/savar/network_resilience/n5_event_accessibility_v2/analysis_summary.json) | Reproducible Savar event-location road-disruption scenario and caveats |
| [PROJECT_MASTERPLAN.md](PROJECT_MASTERPLAN.md) | Research scope and system architecture |
| [SCIENTIFIC_METHOD.md](SCIENTIFIC_METHOD.md) | Evidence rules, methods, validation and limitations |
| [DATA_SOURCES.md](DATA_SOURCES.md) | Data provenance, access routes and quality status |
| [API_INVENTORY.md](API_INVENTORY.md) | Backend and external API inventory |
| [PROJECT_DECISIONS.md](PROJECT_DECISIONS.md) | Decision log |
| [PHASE_TRACKER.md](PHASE_TRACKER.md) | Progress and next review gates |
| [docs/SETUP.md](docs/SETUP.md) | Local setup and run instructions |

## Quick start

~~~bash
make setup
make backend    # http://localhost:8000  (API docs: /docs)
make frontend   # http://localhost:5173
make test
~~~

See docs/SETUP.md for prerequisites and environment configuration.

For production API/frontend hosting, see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Reproducibility and data

Large source and processed files are stored through Git LFS. After cloning, install Git LFS and retrieve the objects:

~~~bash
git lfs install
git lfs pull
~~~

The code CI and data-integrity audit are separate. The `Data integrity audit` GitHub Actions workflow pulls the complete LFS archive, verifies each hydrated object against its committed SHA-256 and declared size, hashes ordinary data files, and commits the generated inventory under `reports/data_audit/`. To repeat the check locally after `git lfs pull`, run `python scripts/audit_data_inventory.py --strict`.

## Research integrity

- Observations, mapped context, terrain-derived proxies and hypothetical simulations must remain distinguishable.
- Candidate priorities are investigation priorities, not validated hazard rankings.
- Missing mapped drainage does not prove that a physical drain is absent.
- Model outputs are conditional on DEM resolution, conditioning choices, OSM completeness and network assumptions.
- Every new dataset or result must have source, retrieval details, processing parameters, checksums where available, and limitations recorded.
