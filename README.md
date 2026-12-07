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
- Rainfall station quality audits and a regional IIT Madras IDF portal capture for Bhayli.
- Research inventory and processed engineering outputs stored in Git LFS.

**Important evidence boundary:** no Sentinel-1/GFM observed flood-event layer is currently established in this repository. Terrain-derived flow accumulation, mapped waterways, candidate corridors and hypothetical closures are not proof of observed inundation, road flooding, culvert failure or actual road closure. The Gujarat telemetry rainfall series has documented quality and coverage problems and is not accepted as design rainfall. The IDF capture is regional context, not a site-calibrated rainfall model.

See [docs/RESEARCH_STATUS.md](docs/RESEARCH_STATUS.md) for detailed status, key results and caveats.



## Competition submission direction

The submission sprint is governed by [SUBMISSION_EXECUTION_PLAN.md](SUBMISSION_EXECUTION_PLAN.md). The system design is in [docs/TECHNICAL_DESIGN.md](docs/TECHNICAL_DESIGN.md), the feasibility and indicative cost study is in [docs/FEASIBILITY_STUDY.md](docs/FEASIBILITY_STUDY.md), and the English submission draft and BOM are in [submission/](submission/). The proposed engineering solution is **R-ACCESS — Resilient Access Continuity and Early-warning Support System**: evidence-led corridor screening, local water-level monitoring, human-verified incident handling, alternate-route analysis and recovery workflows.

The existing repository is a strong research/platform foundation, not yet a complete competition submission. The current evidence supports terrain-derived screening and hypothetical network stress tests; it does **not** establish observed flooding, validated catchments, deployed sensors or calibrated flood forecasts. The plan maps every work package to WFEO's judging criteria and required technical design, feasibility study and prototype.

## Platform

- **Backend:** Python, FastAPI, GeoPandas/Rasterio and NetworkX.
- **Frontend:** React, TypeScript, Vite and Leaflet.
- **Data:** GeoJSON, CSV, GeoTIFF and OSM PBF; large binary assets are versioned with Git LFS.
- **Evidence classes:** context, environmental susceptibility and simulated disruption remain distinct from observed flood evidence.

The current web interface supports study-area discovery, mapped context layers, map inspection, measurement tools, basemap selection, dataset-integrity reporting and an R-ACCESS Operations prototype. The Operations view demonstrates synthetic sensor readings, alert-state handling, human review and the precomputed hypothetical Bhayli closure result. It is a digital workflow demonstration, not a live sensor service or authority-grade road-status system.

## Read first

| File | Purpose |
|---|---|
| [docs/RESEARCH_STATUS.md](docs/RESEARCH_STATUS.md) | Current datasets, results, caveats and next research priorities |
| [docs/DATA_GAP_ASSESSMENT_20261207.md](docs/DATA_GAP_ASSESSMENT_20261207.md) | Challenge-aligned data gaps, authoritative source leads and engineering work packages |
| [docs/FIELD_SURVEY_PROTOCOL.md](docs/FIELD_SURVEY_PROTOCOL.md) | Safe, repeatable drainage, road-crossing and flood-event field evidence collection |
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

## Reproducibility and data

Large source and processed files are stored through Git LFS. After cloning, install Git LFS and retrieve the objects:

~~~bash
git lfs install
git lfs pull
~~~

A successful code checkout does not prove that every large data object has been downloaded. Confirm the local LFS checkout before running data-dependent workflows. To generate a SHA-256 inventory and verify every tracked LFS object against its Git pointer, run `python scripts/audit_data_inventory.py --strict`. The GitHub Actions workflow `Data integrity audit` performs the full LFS pull and publishes an inventory artifact.

## Research integrity

- Observations, mapped context, terrain-derived proxies and hypothetical simulations must remain distinguishable.
- Candidate priorities are investigation priorities, not validated hazard rankings.
- Missing mapped drainage does not prove that a physical drain is absent.
- Model outputs are conditional on DEM resolution, conditioning choices, OSM completeness and network assumptions.
- Every new dataset or result must have source, retrieval details, processing parameters, checksums where available, and limitations recorded.
