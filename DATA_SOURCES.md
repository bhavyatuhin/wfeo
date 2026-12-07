# Data sources

**Current status (2026-12-07):** raw and processed datasets are present under data/ and are versioned in Git LFS where appropriate. The source register distinguishes acquired inputs from sources that remain planned or unverified. A committed file is not automatically a quality-approved analytical input.

> **Verification status.** Provider facts below (licence, resolution, latency, versions) were written
> from general knowledge during Phase 0 and have **not** been checked against provider documentation
> (the setup sandbox could not reach the providers). Every entry is therefore **UNVERIFIED**. Before a
> dataset is first used, Phase 1/2 must open the provider's official documentation, correct this file,
> record the URL and the date checked, and change the status to VERIFIED. Newer product versions or
> licence changes may exist; do not assume these notes are current.

## Record format (required for every dataset)

Name | Evidence class | Provider and access route | Licence and attribution wording | Spatial resolution |
Temporal coverage / resolution | Product version | Retrieval date (UTC) | File hash (SHA-256) | Known limitations |
Credentials needed | Verification status

Each acquisition also writes `data/manifests/<dataset_id>_<UTC timestamp>.json` with: request
URL/parameters, retrieval time, tool versions, output file names and SHA-256, and the `Provenance` fields.

## Summary

| Dataset | Used for | Evidence class | Credentials | Acquired | Verified |
|---|---|---|---|---|---|
| OpenStreetMap | Roads, mapped facilities | context | none | Yes — regional extracts | Partial; extract metadata/licence review pending |
| Copernicus DEM | Terrain -> susceptibility | context (input); derived index is `environmental_susceptibility` | none expected | Yes — Savar/Bhayli DEMs and Bhayli mosaic | Product/source metadata review pending |
| NASA GPM IMERG | Rainfall forcing | context | Earthdata login | No | No |
| Sentinel-1 (CDSE) | SAR-detected flood extent | `observed_flood` (after classification) | CDSE account | No | No |
| WorldPop | Population distribution | context | none expected | No | No |
| ESA WorldCover 2021 | Land-cover context | context | none | Yes — Bhayli tile and clip | Source/licence attribution review pending |
| Gujarat SW-GW telemetry | Rainfall context / quality audit | context | none | Yes — 1991–2020 and 2021–2025 CSVs | Quality concerns; rejected for design rainfall |
| IIT Madras IDF portal | Regional design-rainfall context | context | portal capture | Yes — Bhayli point capture, 54 normalized records | Regional estimate; baseline period and site transferability unresolved |
| Open-Meteo (optional) | Weather context | context | none (free tier) | No | No |

## 1. OpenStreetMap (roads, facilities)

- **Provider/access:** OpenStreetMap contributors, via OSMnx (Overpass API). Rolling, crowd-sourced database.
- **Licence (preliminary):** Open Database Licence (ODbL) 1.0. Attribution: "(c) OpenStreetMap contributors".
  Derived databases may carry share-alike obligations. See D-014. https://www.openstreetmap.org/copyright
- **Resolution:** vector; geometric accuracy varies by contributor.
- **Temporal:** continuously edited, so each extraction must record its timestamp. Results change between runs.
- **Limitations:** completeness and tagging vary (road class, `maxspeed`, `lanes`, `oneway`, bridges/culverts, surface);
  facilities may be missing or mis-tagged; no flood-closure or drainage information; network topology may need
  cleaning (OSMnx simplification/consolidation choices change results and must be recorded).
- **Credentials:** none. Overpass has usage limits; be polite and cache.

## 2. Copernicus DEM (GLO-30)

- **Provider/access:** Copernicus programme (ESA/EU); GLO-30 is distributed through several routes (including
  Copernicus Data Space and public cloud buckets). Route to be fixed in Phase 2.
- **Licence (preliminary):** Copernicus DEM licence, free to use with a required attribution statement.
  Copy the exact wording from the provider when verifying.
- **Resolution:** ~30 m (1 arc-second) posting.
- **Temporal:** a static product built from satellite data from roughly the early-to-mid 2010s (to verify).
- **Limitations:** a **surface** model: buildings and vegetation are included, so it is not bare earth;
  rapid land-filling or construction after the acquisition epoch is not represented; ~30 m cells cannot represent
  narrow drains, culverts, or road embankment heights; stated vertical accuracy (to verify) may be comparable
  to the relief that controls urban flooding in a flat delta area; no hydrology or drainage infrastructure.
- **Derived layers (planned):** relative elevation, slope, elevation above nearest drainage -> `environmental_susceptibility`.

## 3. NASA GPM IMERG

- **Provider/access:** NASA GES DISC via Earthdata (e.g. `earthaccess` or direct HTTPS). Version to fix when verifying (likely V07).
- **Licence (preliminary):** NASA open data; cite the dataset DOI.
- **Resolution:** ~0.1 deg (~10 km) grid, 30-minute precipitation estimates. Early/Late/Final runs differ in
  latency and quality (Final uses gauge calibration and is available months later, to verify).
- **Limitations:** the 5-15 km2 study area spans roughly one to four cells, so IMERG gives **no spatial rainfall detail
  inside the area**; satellite estimates have bias in intense monsoon convection; uncalibrated runs differ from Final.
  Use for event timing and magnitude only.
- **Credentials:** free Earthdata Login (`EARTHDATA_USERNAME`/`EARTHDATA_PASSWORD`).

## 4. Sentinel-1 via Copernicus Data Space Ecosystem

- **Provider/access:** ESA Copernicus Sentinel-1 C-band SAR; catalogue and download via CDSE (OData/STAC APIs; OAuth token).
- **Licence (preliminary):** free, full and open under the Copernicus Sentinel data terms; attribution along the lines of
  "Contains modified Copernicus Sentinel data [year]" (confirm exact wording).
- **Resolution:** typical IW GRD products ~10 m pixel spacing (true resolution coarser); VV/VH polarisations.
- **Temporal:** revisit depends on which satellites were operating over Bangladesh at each date (to verify); coverage of any
  particular flood date is **not guaranteed**. The acquisition catalogue must be queried before any event is chosen (D-015).
- **Limitations:** open-water detection by backscatter thresholding/change detection; **urban flooding is hard to detect**
  (double-bounce, layover/shadow, narrow streets, vegetation, wind roughening); non-detection is not evidence of dryness;
  cloud-independent but timing is fixed by overpass and rarely coincides with peak flooding; needs a permanent-water mask
  and pre-event reference. The result is "SAR-detected inundation", not ground truth.
- **Credentials:** free CDSE account (`CDSE_USERNAME`/`CDSE_PASSWORD`).

## 5. WorldPop

- **Provider/access:** WorldPop (University of Southampton) gridded population for Bangladesh. Version and
  constrained/unconstrained variant to be chosen and justified in Phase 5.
- **Licence (preliminary):** typically CC BY 4.0 (confirm per dataset).
- **Resolution:** typically ~100 m (3 arc-seconds); a given year (2020 is a common vintage; to verify).
- **Limitations:** **modelled estimates**, not a census count or building-level data; top-down disaggregation of
  administrative totals using covariates; uncertainty is higher in dense informal areas; year may differ from the
  flood events; the grid is finer than IMERG but coarser than individual buildings.

## 6. Open-Meteo (optional)

- **Provider/access:** Open-Meteo forecast and historical weather APIs.
- **Licence (preliminary):** free tier for non-commercial use with attribution; data licensed CC BY 4.0 (confirm).
  Paid keys are not to be purchased without approval.
- **Resolution:** model/reanalysis-based gridded values, coarse relative to the study area.
- **Limitations:** model output, not station observation; rainfall is not a substitute for IMERG evidence.
- **Credentials:** none for the free tier.

## Derived layers register (planned; none exist)

| Layer | Evidence class | Inputs | Method reference |
|---|---|---|---|
| Road graph | context | OSM | SCIENTIFIC_METHOD.md section 3 |
| Terrain susceptibility index | `environmental_susceptibility` | Copernicus DEM | section 5.2 |
| SAR-detected flood extent (per acquisition) | `observed_flood` | Sentinel-1 | section 5.1 |
| Rainfall event accumulations | context | IMERG | section 5.3 |
| Gridded population | context | WorldPop | section 6 |
| Disrupted edge sets | `simulated_disruption` | road graph + a hazard layer + a rule | section 7 |


## Acquired data and analytical status (2026-12-07)

### OpenStreetMap
Regional OSM extracts are stored under data/raw/osm_extracts/, including bangladesh-latest.osm.pbf, western-zone-latest.osm.pbf, ZIP source packages and boundary-audit material. OSM is context data, not authoritative evidence of road passability, drainage or flood exposure. Record the exact extract timestamp and attribution/ODbL obligations before publication.

### Copernicus DEM
Savar and Bhayli DEM inputs are stored under data/raw/elevation/copernicus/. Derived terrain and hydrology rasters are under data/processed/{savar,bhayli}/. Bhayli also has a 15 km mosaic in EPSG:32643 at 30 m. Treat the DEM as a surface model with limitations for urban microtopography, drains, culverts and road levels.

### ESA WorldCover
The ESA WorldCover 2021 10 m source tile is stored under data/raw/land_cover/; a Bhayli clip is under data/processed/bhayli/engineering/land_cover_worldcover_2021_v1/. It is land-cover context, not a calibrated runoff coefficient map. Confirm product attribution and licence wording from the official release before external distribution.

### Gujarat rainfall telemetry
The Gujarat SW-GW hourly telemetry files are under data/raw/rainfall/gujarat_sw_gw/. The project quality audit identified serious temporal and value anomalies, including a high share of repeated/extreme values at the nearest Padra_1 station and sparse coverage. Do not use these records as design rainfall or silently repair/scale them. The manual daily dataset pages were identified but are not yet integrated/verified.

### IIT Madras IDF portal capture
The three portal tables (historical, lower confidence interval, upper confidence interval) are stored under data/raw/bhayli/idf_iitm_portal_capture/; normalized output and source notes are under data/processed/bhayli/engineering/idf_design_rainfall_v1/. The selected portal point is approximately 3.8 km southeast of the Bhayli project centre. It is regional gridded/model output, not a local gauge record. The captured source does not state the baseline period; do not invent one. Derived rainfall depths are portal intensity multiplied by duration, not observed storm totals.

### Not acquired / not established
NASA GPM IMERG, dated Sentinel-1/GFM flood-event classifications and WorldPop population grids are not established as committed project datasets. Therefore no observed flood-event record or validated population-impact estimate is currently claimed.
