# Project masterplan

*Project name: intentionally not yet chosen.*

## 1. Purpose

Engineering application for **WFEO 2027, Challenge 4: Resilient Urban and Territorial Transport
Systems**. It examines how urban flooding disrupts the road network of one study area in Savar,
Bangladesh, and what affordable interventions would best protect access to essential services.

### Research question

> In a defined 5-15 km2 area of Savar, how much does flooding reduce residents' access to essential
> services through road disruption, which road segments drive that loss, and which interventions
> affordable within a fixed budget best preserve access?

The question is deliberately about *access*, not only about water depth or road closure counts.

## 2. Scope

**In scope:** one study area (5-15 km2, to be chosen at the Phase 1 review gate); drivable road
network; mapped essential facilities; terrain, rainfall and SAR-detected flood observations;
scenario-based disruption; accessibility and population impact; budget-constrained intervention
selection; a web interface to inspect inputs and results.

**Out of scope (unless the scope is changed in PROJECT_DECISIONS.md):**
real-time flood forecasting; hydrodynamic or hydraulic drainage modelling; whole-city or national
analysis; traffic-demand or congestion modelling; transit and non-motorised modes; any claim of
predicting a specific future flood.

## 3. Capabilities and where they live

| # | Capability | Module (planned, under `backend/app/`) | Phase |
|---|---|---|---|
| 1 | Acquire real road-network data | `acquisition/osm.py` | 1 |
| 2 | Road connectivity and criticality | `network/` | 1, 4 |
| 3 | Elevation, rainfall, historical flood observations | `acquisition/`, `hazard/` | 2-3 |
| 4 | Simulate road disruptions | `simulation/` | 4 |
| 5 | Service accessibility and population impact | `accessibility/` | 5 |
| 6 | Intervention optimisation under a fixed budget | `optimisation/` | 6 |
| - | Provenance, config, geometry (exists now) | `core/` | 0 |

Only `core/`, `api/` and `main.py` exist in Phase 0. Other packages are created when their phase starts.

## 4. Architecture

```
 External providers                 Backend (Python, FastAPI)                 Frontend
 -----------------                  -------------------------                 --------
 OpenStreetMap  --OSMnx-->   acquisition -> data/raw  (+ manifest, sha256)
 Copernicus DEM ----------->            |
 NASA GPM IMERG ----------->            v
 Sentinel-1 (CDSE) -------->   hazard: observed | susceptibility   (separate layers)
 WorldPop ----------------->            |
 Open-Meteo (optional) ---->            v
                              network (NetworkX) -> simulation -> accessibility -> optimisation
                                        |
                                        v
                              FastAPI  /api/*  <-------- React + TypeScript + Leaflet
```

- **Storage:** file-based first (GeoPackage/GeoParquet/GeoTIFF/GraphML under `data/`, never in Git),
  each with a manifest in `data/manifests/` (tracked). PostGIS only when a concrete need appears (D-005).
- **CRS:** exchange in EPSG:4326, computation in EPSG:32646 (D-004).
- **Provenance:** every layer carries a `Provenance` record (`app/core/evidence.py`) that forbids
  mislabelling observed, susceptible and simulated information.

## 5. Evidence classes (core rule)

| Class | Meaning | Example |
|---|---|---|
| `observed_flood` | Flooding detected by a sensor on a dated acquisition | SAR-derived water extent |
| `environmental_susceptibility` | Terrain/hydrology-derived proneness; not an event | Elevation-above-drainage index |
| `simulated_disruption` | Road closures produced by our own scenario rules | "Close edges below index X" |
| `context` | Non-flood inputs | Roads, facilities, population, rainfall |

These are never merged into one "flood" layer, in code, API or interface.

## 6. Phases

Detail, exit criteria and status are in [PHASE_TRACKER.md](PHASE_TRACKER.md).

0. Foundation
1. Study area and road network
2. Terrain, rainfall and flood-observation data
3. Hazard layers (observed vs susceptibility)
4. Disruption simulation and criticality
5. Accessibility and population impact
6. Intervention optimisation
7. Integration, validation and reporting

Every phase ends at a **review gate**: work stops until a human reviews it.

## 7. Definition of done (any task)

1. Behaviour implemented; important calculations have known-answer tests that pass.
2. No invented data, responses or measurements; anything synthetic is labelled.
3. Datasets used are documented in DATA_SOURCES.md; endpoints in API_INVENTORY.md.
4. Decisions logged; PHASE_TRACKER.md updated; method changes reflected in SCIENTIFIC_METHOD.md.
5. Commands needed to reproduce are documented.

## 8. Principal risks

| Risk | Consequence | Mitigation |
|---|---|---|
| Few usable Sentinel-1 acquisitions during floods | Weak observed-flood record | Query the real acquisition catalogue first; report gaps; never fill them |
| Urban SAR flood detection is unreliable | Under-detected flooding on roads | State limitation; treat as lower bound; validate where possible |
| IMERG (~0.1 deg) is far coarser than the study area | No spatial rainfall detail inside the area | Use for event timing/magnitude only |
| DEM is a surface model, older than current land cover | Susceptibility errors in built areas | Document; test sensitivity |
| OSM completeness varies | Missing roads/facilities | Screen candidate areas; document |
| Cost data for interventions not available | Optimisation numbers not credible | Costs carry a source or an "assumption" flag; sensitivity analysis |
| Sandbox cannot reach some providers | Acquisition must run on the researcher's machine | Acquisition is scripted and manifest-based |
