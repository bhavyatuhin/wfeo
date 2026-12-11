# Data sources

**Current status (2026-12-08):** raw and processed datasets are present under data/ and are versioned in Git LFS where appropriate. The source register distinguishes acquired inputs from sources that remain planned or unverified. A committed file is not automatically a quality-approved analytical input.

> **Verification status (reviewed 2026-12-08).** The official provider portals and selected
> product documentation linked below were checked on 2026-12-08. This verifies that the source and
> access route exist; it does not automatically verify that a particular file is complete, current,
> licensed for redistribution, geographically suitable, or fit for engineering design. Each acquired
> asset still needs its own retrieval date, version, licence/attribution review, checksum and limitations.
> Do not upgrade a source to engineering-grade evidence merely because it is an official source.

## Record format (required for every dataset)

Name | Evidence class | Provider and access route | Licence and attribution wording | Spatial resolution |
Temporal coverage / resolution | Product version | Retrieval date (UTC) | File hash (SHA-256) | Known limitations |
Credentials needed | Verification status

Each acquisition also writes `data/manifests/<dataset_id>_<UTC timestamp>.json` with: request
URL/parameters, retrieval time, tool versions, output file names and SHA-256, and the `Provenance` fields.

## Summary

| Dataset | Used for | Evidence class | Credentials | Acquired | Verified |
|---|---|---|---|---|---|
| OpenStreetMap — Western Zone PBF (Bhayli) | Roads, mapped healthcare/emergency features, mapped waterways and waterbodies | context only | none | Yes — complete segments in a 2 km buffer | ODbL 1.0; node topology audited; OSM hydrography is not a municipal drainage register |
| OpenStreetMap — Bangladesh PBF (Savar) | Roads and mapped facilities | context only | none | Yes — regional extract | ODbL 1.0; Savar still requires buffered-network topology audit |
| Copernicus DEM | Terrain -> susceptibility | context (input); derived index is `environmental_susceptibility` | none expected | Yes — Savar/Bhayli DEMs and Bhayli mosaic | Product/source metadata review pending |
| NASA GPM IMERG V07B | Regional/event rainfall context | context | Earthdata login | No | Official product/access route verified; no local time series acquired |
| Sentinel-1 (CDSE) | SAR-detected flood extent | `observed_flood` (after classification) | CDSE account | No | Catalogue/product access verified; no event-specific scenes queried or classified |
| Copernicus Global Flood Monitoring (GFM) | Date-selectable Sentinel-1 observed flood extent via public WMS-T | `observed_flood` (external observation layer) | No account for public WMS-T | Integrated in the web map; not locally archived or validated for either case-study event | 20 m sampling; date/acquisition dependent; inspect exclusion/quality information; urban fabric and vegetation can limit SAR detection; a transparent layer is not proof of no flooding |
| NASA OPERA DSWx-S1 | Open-water event context | `observed_flood` only after local QA | NASA Earthdata / PO.DAAC | No | Product starts September 2024; minimum mapping target is broad open water, not narrow urban street flooding |
| ASF Sentinel-1 GRD archive | Event/pre-event/post-event SAR scene inventory for October 2023 | catalogue metadata only until scenes are downloaded and classified | Public ASF catalogue search; free NASA Earthdata Login required for download | 11 unique IW GRD scenes acquired; all 11 footprints cover the N5 landmark proxy; no scene acquired on 6 October local date; two same-orbit pre/post candidate pairs identified | No event flood extent or water depth inferred from scene availability |
| BWDB SW69 Savar | Dhaleswari river-stage boundary context | context | BWDB account/data request; listed fees apply | Station metadata only | Tidal station and availability verified; historical readings not acquired; 3-hourly tariff is BDT 500/station-year plus BDT 200 account registration fee listed by BWDB |
| WorldPop Global2 R2025A | Population-weighted access | modelled population + network-distance context | none | Yes — Bhayli and Savar 2025 100 m rasters acquired; Savar analysis revision 5 executed and versioned | Modelled constrained estimates; Savar exact 111.083 m N5 closure scenario changes the nearest pharmacy route for ~518.5 population-weighted people, but changes no nearest hospital/clinic route and makes no additional population unreachable; this is not a flood impact estimate |
| ESA WorldCover 2021 | Land-cover context | context | none | Yes — Bhayli tile and clip | Source/licence attribution review pending |
| Gujarat SW-GW telemetry | Rainfall context / quality audit | context | none | Yes — 1991–2020 and 2021–2025 CSVs | Quality concerns; rejected for design rainfall |
| IIT Madras IDF portal | Regional design-rainfall context | context | portal capture | Yes — Bhayli point capture, 54 normalized records | Regional estimate; baseline period and site transferability unresolved |
| Savar 2023 event evidence | Event chronology and reported road/drain impacts | media-reported context | none | Yes — source register committed | No surveyed footprint or N5 depth; Dhaka rainfall figures remain regional context only |
| FABDEM V1-2 | Independent bare-earth terrain comparison | context | public research download | No | University of Bristol product identified; CC BY-NC-SA 4.0 terms need project-use review |
| Survey of Bangladesh / NSDI | Independent topographic GIS and MSL vertical-control checks for Savar | context / survey-control lead | NSDI catalogue; provider-specific terms | No | Catalogue lists 2023 Dhaka-surroundings GIS (90/245 sheets) and 1:25,000 3rd edition (136/980 sheets), plus MSL control points; Savar sheet coverage and downloadable layers not yet confirmed |
| Open-Meteo Historical Weather API (ECMWF IFS) | Hourly regional rainfall context for Savar 2023 event | modelled weather context only | No API key for non-commercial use | Acquired 1–10 October 2023 hourly series; five sample points all resolve to one grid cell at 23.86643 N, 90.28571 E | ~9 km model grid; daily precipitation 58.1 mm (5 Oct), 45.9 mm (6 Oct), 42.8 mm (7 Oct); not a gauge record, spatially independent samples or design rainfall |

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
- **Accuracy statement:** provider reports GLO-30 absolute vertical accuracy below 4 m (90% linear error), relative vertical accuracy below 2 m on slopes at or below 20% and below 4 m on steeper slopes, and absolute horizontal accuracy below 6 m (90% circular error). These are product-level specifications, not a local Savar validation result.
- **Limitations:** a **surface** model: buildings and vegetation are included, so it is not bare earth;
  rapid land-filling or construction after the acquisition epoch is not represented; ~30 m cells cannot represent
  narrow drains, culverts, or road embankment heights; stated vertical accuracy (to verify) may be comparable
  to the relief that controls urban flooding in a flat delta area; no hydrology or drainage infrastructure.
- **Derived layers (planned):** relative elevation, slope, elevation above nearest drainage -> `environmental_susceptibility`.

## 3. NASA GPM IMERG

- **Provider/access:** NASA GES DISC via free Earthdata Login (e.g. `earthaccess` or direct HTTPS). Current product directory lists V07B, January 1998–present.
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

## 4a. Copernicus Global Flood Monitoring (GFM) — public WMS-T

- **Provider/access:** Copernicus Emergency Management Service Global Flood Monitoring, operated by the Expert Flood Monitoring Alliance. Public WMS-T endpoint: `https://geoserver.gfm.eodc.eu/geoserver/gfm/wms`.
- **Map layer:** `gfm:observed_flood_extent_group_layer`; requests use the WMS `TIME` dimension with a selected observation date.
- **Product:** ensemble observed flood extent derived from Sentinel-1 SAR. It is separate from the project's terrain-derived flow-corridor screening and media-reported event evidence.
- **Attribution:** "Flood observations © Copernicus Emergency Management Service Global Flood Monitoring (GFM), Sentinel-1".
- **Limitations:** product availability follows Sentinel-1 acquisitions and processing; the layer may be transparent for a date without a mapped product. The GFM exclusion mask identifies areas where SAR water mapping is not technically feasible, including some urban and dense-vegetation settings. Non-detection is not evidence of dryness. Cross-check with local event evidence and national hydro-meteorological sources before interpreting a result.
- **Status:** connected as an external, date-selectable WMS-T in the frontend; no case-study-specific GFM flood polygon has yet been archived, independently validated or used to calibrate the network scenarios.

Official product and access documentation:
- https://extwiki.eodc.eu/GFM/PUM/Products
- https://extwiki.eodc.eu/GFM/PUM/DataAccess/WMS-T

## 5. NASA OPERA Dynamic Surface Water Extent from Sentinel-1 (DSWx-S1)

- **Provider/access:** NASA/JPL OPERA, distributed through PO.DAAC and Earthdata Search. Product specification and access guides: https://www.jpl.nasa.gov/go/opera/products/dswx-product-suite/ and https://data.nasa.gov/dataset/opera-dynamic-surface-water-extent-from-sentinel-1-version-1-5d63c.
- **Product:** Version 1, 30 m posting on the MGRS grid; forward production began in September 2024; nominal revisit frequency is about 6–12 days.
- **Detection scope:** the published DSWx-S1 product targets open inland water bodies larger than approximately 3 ha and 200 m wide. It is not a street-drain, culvert or narrow-road-waterlogging detector.
- **Study use:** potential regional open-water context for events from late 2024 onward, subject to catalogue coverage, acquisition timing, confidence flags, permanent-water masking and local validation. It cannot provide an OPERA DSWx-S1 product for the 2019 Bhayli TP-3/TP-4 reports.
- **Limitations:** urban surfaces, vegetation, radar shadow, double-bounce and small/narrow inundation can confound classification. Non-detection is not evidence that a road was dry. DSWx-S1 is not yet acquired or processed for either project study area.
- **Licence/attribution:** retain the exact provider attribution for modified Copernicus Sentinel data in the downloaded product documentation; do not assume that a derived layer is ground truth.

## 6. BWDB SW69 Savar water-level station

- **Provider/access:** Bangladesh Water Development Board (BWDB), Hydroinformatics & Flood Forecasting Circle. Official availability report: https://www.hydrology.bwdb.gov.bd/includes/water_level_data_available_print.php; data view and request pathways: https://hydrology.bwdb.gov.bd/.
- **Station:** SW69, Savar, Dhaleswari River; tidal; 23.8403 N, 90.2439 E. The official availability report lists 1 April 1945 through 30 September 2026.
- **Current project status:** station metadata is georeferenced in `data/raw/savar/bwdb_sw69_savar_station.geojson`; the actual time series is not in the repository. A precise request specification is committed at `docs/requests/BWDB_SW69_DATA_REQUEST.md`.
- **Use:** river-stage boundary/context for Savar, not local storm-drain water depth. Obtain actual observations with time step, datum, missing-data and quality flags before using them.
- **Access/cost:** BWDB's published rate chart lists 3-hourly water-level data at BDT 500 per station-year and tidal daily high-low data at BDT 400 per station-year. Its registration page lists a BDT 200 registration fee and requires identity documentation for Bangladesh residents. These are published tariffs, not a final quote; confirm charges, format and reuse terms before any payment. No account or purchase has been made. The FFWC API overview is https://api.ffwc.gov.bd/; developer documentation is registration-dependent.

## 7. WorldPop

- **Provider/access:** WorldPop (University of Southampton), Global2 R2025A constrained population, retrieved through the public WorldPop API v3 `POST /v3/raster` endpoint.
- **Bhayli acquisition:** 2025, 100 m grid, EPSG:4326, exact project-defined boundary polygon. Raster: `data/raw/population/worldpop/bhayli_2025_100m.tif`; source manifest: `data/manifests/worldpop_bhayli_2025_100m.json`; analysis copy: `data/processed/bhayli/engineering/population_weighted_access_v1/worldpop_manifest.json`.
- **Licence:** CC BY 4.0. DOI: https://doi.org/10.5258/SOTON/WP00839. Attribution: WorldPop Global2 R2025A, University of Southampton.
- **Use:** population weighting for network-distance stress tests. The API also returns a modelled total for the exact polygon; the raster cell weights are areal-fraction clipped and proportionally normalized to that total.
- **Savar analysis:** `data/processed/savar/engineering/population_weighted_access_v1/population_access_metrics.json` uses the exact 111.083 m mapped N5 segment between OSM nodes 5619406354 and 2987573545 on way 384957857 as a hypothetical closure. The model covers 362,679.87 WorldPop-estimated people in the project boundary; 362,598.39 have a baseline directed route to a mapped healthcare-related facility and 81.48 fall in a disconnected road component. The closure adds no newly unreachable population; the nearest-pharmacy route becomes longer for 518.50 population-weighted people, while nearest hospital/clinic access is unchanged. This is network-distance context, not observed disruption or service availability.\n- **Limitations:** **modelled estimates**, not census counts or household records. The 2025 layer is not a 2026 observed population. Within-cell residential locations are unknown; informal-settlement and small-area errors remain possible. 7,706.86 population-weighted people have a nearest-road snap over 100 m; maximum snap is 252.20 m. Facility locations are not verified entrances.
- **Official access/documentation:** https://api.worldpop.org/v3/docs and https://www.worldpop.org/.

## 8. Open-Meteo historical weather context

- **Provider/access:** Open-Meteo Historical Weather API, ECMWF IFS model; `scripts/acquire_savar_rainfall_context.py` records the request and retrieval metadata in `data/raw/savar/open_meteo_ecmwf_ifs_rainfall_2023-10.json`.
- **Official model description:** ECMWF IFS is approximately 9 km and hourly; see https://open-meteo.com/en/docs/historical-weather-api. The API documentation states the IFS archive is available from 2017.
- **Savar event window:** 1–10 October 2023, Asia/Dhaka. Five nominal sample points (centre/north/south/east/west) all resolve to the same returned grid cell (23.86643 N, 90.28571 E; model elevation 12 m). They are repeated queries to one model cell, not five independent spatial samples.
- **Modelled daily precipitation:** 29.0 mm (4 Oct), 58.1 mm (5 Oct), 45.9 mm (6 Oct), 42.8 mm (7 Oct). The hourly series has a maximum reported hourly precipitation of 16.0 mm at 01:00 local on 7 October. Values are model output and must not be interpreted as Savar gauge observations.
- **Licence/attribution:** Open-Meteo documents CC BY 4.0 data licensing; include attribution and review current terms before redistribution.
- **Limitations:** one ~9 km cell cannot resolve intra-Savar rainfall gradients or street-scale rainfall. These data provide event chronology only, not design rainfall, flood depth or hydrologic calibration.

## Derived layers and analyses register (reviewed 2026-12-08)

The earlier "planned; none exist" register was stale. The following derived products are already committed. Their existence does not imply validation or operational readiness.

| Layer / analysis | Evidence class | Current status | Coverage and qualification |
|---|---|---|---|
| OSM road geometry and nodes | context | Implemented | Savar and Bhayli; mapped geometry, not verified road condition/passability |
| Mapped waterways and waterbodies | context | Implemented | Both study areas; OSM coverage is incomplete and does not represent a surveyed drain inventory |
| Explicit-tag OSM drainage candidates | infrastructure context | Implemented | In-boundary hydrology layer has 2 drain candidates; 2 km buffered transport context has 13 candidates (8 drain, 3 culvert-tag, 2 ditch), 2 inside boundary and 11 outside; nearest candidate is 1,113.24 m from the media-landmark proxy and none are within 1 km. Not a municipal inventory or hydraulic connectivity proof |
| DEM, slope, fill depth, D8 flow direction and accumulation | environmental susceptibility / terrain context | Implemented | Both areas; 30 m surface DEM and conditioning scenarios; not hydraulic simulation |
| Terrain susceptibility proxies | environmental susceptibility | Implemented | Bhayli slope, relative elevation and distance-to-mapped-water proxies; not flood probability |
| Terrain-derived road screening and waterway proximity | environmental susceptibility / context | Implemented | Both areas; corridor overlaps and proximity are investigation screens, not confirmed exposed links |
| Candidate catchment delineation | terrain-derived screening | Implemented | Bhayli only; highly sensitive to depression-conditioning assumptions and not surveyed watersheds |
| BWDB SW69 Savar river-gauge station metadata | context | Implemented; time-series acquisition blocked on BWDB request/account | Official tidal Dhaleswari station location and availability dates are georeferenced; historical readings are not acquired. A precise data request is prepared at `docs/requests/BWDB_SW69_DATA_REQUEST.md` |
| Field-investigation register | field-priority screening | Implemented | Bhayli only; candidate road overlaps, not confirmed culverts or drain structures |
| Hypothetical road-closure accessibility comparison | simulated_disruption | Implemented | Bhayli mapped-ford scenario and Savar N5 reported-event segment scenario; separate closure assumptions, not observed full closures |
| Event-specific SAR flood extent | observed_flood | Not established; scene catalogue complete for Savar only | 11 unique ASF Sentinel-1 IW GRD scenes cover the N5 landmark proxy; no acquisition on 6 Oct 2023; two same-geometry pre/post candidate pairs (2–14 Oct and 4–16 Oct) identified, not downloaded or classified |
| Population-weighted service access | context / impact analysis | Implemented for Savar as a hypothetical network-distance stress test | Revision 5 uses exact 111.083 m segment closure; separate hospital/clinic and pharmacy groups; 98 healthcare features; 362,679.87 population estimate; snap diagnostics included. Results do not establish flood impacts or verified service entrances |
| Verified drain/culvert inventory and hydraulic capacity | infrastructure context | Not established | No complete surveyed drain geometry, invert levels, sections, condition, outfalls or pump-operation dataset |

Method references: SCIENTIFIC_METHOD.md sections 3, 5, 6 and 7. Keep observed, susceptibility and simulated evidence separate.


## Acquired data and analytical status (2026-12-08)

### OpenStreetMap
Regional OSM extracts are stored under data/raw/osm_extracts/, including bangladesh-latest.osm.pbf, western-zone-latest.osm.pbf, ZIP source packages and boundary-audit material. OSM is context data, not authoritative evidence of road passability, drainage or flood exposure. Record the exact extract timestamp and attribution/ODbL obligations before publication.

### Copernicus DEM
Savar and Bhayli DEM inputs are stored under data/raw/elevation/copernicus/. Derived terrain and hydrology rasters are under data/processed/{savar,bhayli}/. Bhayli also has a 15 km mosaic in EPSG:32643 at 30 m. Treat the DEM as a surface model with limitations for urban microtopography, drains, culverts and road levels. Product-level vertical accuracy is not local accuracy validation. FABDEM V1-2 is identified as a candidate comparison, not acquired; its CC BY-NC-SA 4.0 licence is non-commercial and must be reviewed before reuse.

### ESA WorldCover
The ESA WorldCover 2021 10 m source tile is stored under data/raw/land_cover/; a Bhayli clip is under data/processed/bhayli/engineering/land_cover_worldcover_2021_v1/. It is land-cover context, not a calibrated runoff coefficient map. Confirm product attribution and licence wording from the official release before external distribution.

### Gujarat rainfall telemetry
The Gujarat SW-GW hourly telemetry files are under data/raw/rainfall/gujarat_sw_gw/. The project quality audit identified serious temporal and value anomalies, including a high share of repeated/extreme values at the nearest Padra_1 station and sparse coverage. Do not use these records as design rainfall or silently repair/scale them. The manual daily dataset pages were identified but are not yet integrated/verified.

### IIT Madras IDF portal capture
The three portal tables (historical, lower confidence interval, upper confidence interval) are stored under data/raw/bhayli/idf_iitm_portal_capture/; normalized output and source notes are under data/processed/bhayli/engineering/idf_design_rainfall_v1/. The selected portal point is approximately 3.8 km southeast of the Bhayli project centre. It is regional gridded/model output, not a local gauge record. The captured source does not state the baseline period; do not invent one. Derived rainfall depths are portal intensity multiplied by duration, not observed storm totals.

### Not acquired / not established
NASA GPM IMERG is not yet acquired for the Savar event. Open-Meteo ECMWF IFS hourly model context is acquired for 1–10 October 2023; all five sample coordinates resolve to one ~9 km cell, so the series is regional model context only. ASF Sentinel-1 GRD catalogue metadata is acquired (11 unique scenes, no event-date acquisition, two pre/post candidates); scene downloads and flood classification remain outstanding. WorldPop 2025 rasters are acquired and Savar population-weighted access revision 5 is committed. Savar's media-reported 2023 event remains contextual evidence, not a surveyed flood footprint. BWDB SW69 actual historical readings, municipal drainage records, field observations and an independently classified flood footprint remain outstanding.


### Survey of Bangladesh / NSDI — Savar topographic and vertical-control lead

The NSDI catalogue lists a 2023 ESRI geodatabase for Dhaka City and Surroundings (90 of 245 map sheets completed, approximately 4 GB), a 2023 1:25,000 topographic-map 3rd-edition GIS database (136 of 980 sheets completed, approximately 13 MB per sheet), and 1D/2D/3D geodetic control-point products including MSL heights. These may provide independent topographic context and benchmarks for DEM vertical checks. A 20 March 2023 report on SoB's large-scale Dhaka City and Surroundings mapping project describes 1:2,500 GIS mapping from aerial photographs and explicitly names Savar among neighbouring areas; the NSDI catalogue also lists 2021–2022 UAV imagery for Dhaka City and Surroundings. Exact Savar coverage and product availability remain unconfirmed.

- Catalogue: https://new.nsdi.gov.bd/datacatalog/
- NSDI access FAQ: https://new.nsdi.gov.bd/faqs/
- The NSDI portal supports OGC GIS services (WMS/WFS/WCS), but access and provider terms vary by dataset.
- **Savar status:** not acquired. Prioritize the 1:2,500 aerial-photo mapping and 2021–2022 UAV imagery if they cover Savar; also verify the 2023 GIS sheet index, native vector access and nearby MSL control-point datum/accuracy/stability. A request specification is committed at `docs/requests/SOB_SAVAR_TOPOGRAPHIC_GIS_REQUEST.md`.
- Do not treat the catalogue entry as evidence that a local DTM, drainage inventory or suitable benchmark has been received.

## Official regional data sources identified (checked 2026-12-08)

These are acquisition leads, not claims that the datasets have already been downloaded or integrated.

### Savar, Bangladesh

| Source | Relevant content | Status and intended use |
|---|---|---|
| [LGED GIS public map](https://gis.lged.gov.bd/Map/Public/published-map) | Savar Upazila selector; LGED/national roads, railway, embankments, waterbodies, health centres, small rivers/khal and community clinics; road inventory exposes ID/type, paved/unpaved length, construction/maintenance year, AADT and IRI | Highest-priority A1 comparison against OSM. Portal supports map export and selected-road inventory reports; bulk geometry export, data dates, accuracy and reuse terms still need confirmation. Request specification: docs/requests/LGED_SAVAR_GIS_DATA_REQUEST.md |
| [LGED Road and Structure Database Management System](https://rsdms.lged.gov.bd/home/landingpage) | Road location, condition, IRI, AADT, construction/maintenance history, bridges, culverts and socio-economic facilities | High-priority request/export candidate; access and study-area coverage still need confirmation |
| [WARPO National Water Resources Database (NWRD)](https://warpo.gov.bd/) and [data distribution procedure](https://warpo.portal.gov.bd/pages/static-pages/6922de3a933eb65569e19299) | Station-based rainfall, water level, discharge, river morphology, river network, catchments and water-resource GIS/time series | High-priority A1 source for hydrology and drainage cross-check. External access is by formal application and may be fee-based; student project requests require supervisor recommendation in published guidance. Request specification: docs/requests/WARPO_NWRD_BDP2100_SAVAR_DATA_REQUEST.md |
| [Bangladesh Delta Plan 2100 Knowledge Portal](https://bdp2100kp.gov.bd/) | Public map exposes drainage map, flood zone, flood-prone area, embankments, waterbodies, rivers, roads, bridges and 2021 population | Map layers identified; bulk GIS download, dates, scale, metadata and reuse terms not verified. Request native datasets, not map screenshots |
| [CEGIS Comprehensive Resource Database](https://ims.cegisbd.com/cegis/Home.aspx) | Metadata, data explorer, statistical, model, survey and image-index resources; links to NWRD, BRIMS and BDP2100 | Secondary acquisition lead for metadata and survey records; actual Savar coverage and external access/fees need confirmation |
| [BWDB Hydrology / FFWC](https://www.hydrology.bwdb.gov.bd/) and [FFWC API](https://api.ffwc.gov.bd/) | Surface-water levels, rainfall, discharge, flood warnings and forecasts | Use only stations and catchments hydrologically relevant to Savar; river levels are not local roadside-drain levels. FFWC developer documentation is provided upon registration |
| [BWDB SW69 Savar gauge availability record](https://www.hydrology.bwdb.gov.bd/includes/water_level_data_available_print.php?dist=&river=#page=3) | Tidal Dhaleswari gauge SW69 at 23.8403 N, 90.2439 E; listed water-level data from 1945-04-01 through 2026-09-30 | Station metadata is committed at data/raw/savar/bwdb_sw69_savar_station.geojson; about 1.55 km from project centre. Actual observations have not been acquired. Published tariff: 3-hourly BDT 500/station-year; tidal daily high-low BDT 400/station-year; registration BDT 200. Request specification is in docs/requests/BWDB_SW69_DATA_REQUEST.md. River-stage context only, not local drain depth |
| [Savar 6 October 2023 waterlogging report](https://www.dhakatribune.com/bangladesh/327241/waterlogging) | Reports drain overflow, N5 traffic disruption near Savar bus stand, and knee-deep water on Tongi–Ashulia–EPZ Road | Source facts are registered in data/raw/savar/event_evidence_2023.json. No surveyed flood footprint or measured depth at the N5 landmark; the knee-deep statement applies to the other named road |
| [Regional Dhaka rainfall reports](https://www.tbsnews.net/bangladesh/dhaka-residents-suffer-constant-rain-causes-waterlogging-traffic-jams-713502) | BMD-attributed 65 mm and 80 mm reports for overlapping 24-hour windows in Dhaka | Registered as secondary regional observations; not Savar gauge data and not summed or spatially assigned to the N5 point |
| [DWASA Stormwater Drainage Master Plan, May 2016](https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com/n/axvjbnqprylg/b/V2Ministry/o/office-dwasa/2024/12/aa79c87dbcba401fa98d6350b9f8041e.pdf) | Savar zone SVR: 218.31 km², 50 sub-catchments, named localities include Savar Paurashava/Ashulia/Kashimpur/Banagram; 20 proposed projects | Planning context only. Much larger than the project circle; Annex-B/Annex-K maps are separate volumes. TBS reported in July 2024 that the 2016 plan had not been implemented over the preceding eight years. Do not treat proposed works as existing assets. Summary: data/raw/savar/dwasa_2016_savar_zone_master_plan_summary.json |
| [RHD Digital Mapping Tool](https://eservices.rthd.gov.bd/live_rhd_road_distance.php) | National, regional and zilla road mapping and road information | Use to cross-check N5 and other higher-order roads; downloadable layer availability not confirmed |

### Bhayli, Vadodara, India

| Source | Relevant content | Status and intended use |
|---|---|---|
| [VMC tender 590/2026-27 — Bhayali TP 04, FP 157 drawings](https://tenders.infralens.in/tender/590-2026-27-366110) and [drawing PDF](https://tenders.infralens.in/dl/2026_VMCVadodar_366110_1/001_DWGs_BHAYALI_TP_4_FP_157.pdf) | Site-specific stormwater layout legend states one 300 mm RCC NP2 pipe (245.47 running metres), 12 catch pits and one percolation well | Documentary design evidence recorded in `data/processed/bhayli/engineering/documentary_drainage_design_evidence_v1.csv`. The document is a mirrored tender drawing, title block undated, purpose REVIEW, no georeferenced coordinates and no as-built verification. Do not associate with P1 candidates or use as constructed assets until VMC confirms location, approval and completion |
| [VUDA Town Planning Scheme register](https://www.vuda.co.in/tpscheme.htm) | Official register lists Bhayli TP Scheme 4 as a final scheme; the table records final approval on 8 Jan 2013 | Confirms the planning-scheme reference for TP 04 FP 157; does not locate the FP 157 parcel or provide drainage geometry |
| [VMC Storm Water Drainage Project PDF](https://vmc.gov.in/pdf/StromWaterDrainage.pdf) | Official VMC description of pipe/rectangular drains, rehabilitated natural kaans and ponds; lists a rehabilitation project from Gotri Talav to Bhayli Kaans and Bhayli-related kaans work | High-priority historic asset/context source. The document is dated 2013; it is not proof of current completion or condition. Request current GIS/as-built drawings, chainages, cross-sections and outfall details |
| [NITI Aayog account of Vadodara GIS](https://frontiertech.niti.gov.in/story/security-on-the-map-how-vadodaras-gis-system-is-reinventing-urban-safety/) | Reports a municipal GIS with roads, properties, stormwater lines, utilities and sensor feeds | High-priority official access lead. The underlying municipal GIS layers are not openly downloadable from this article; request an authorised study-area extract from VMC |
| [VMC Drainage Department](https://vmc.gov.in/DrainageProject.aspx) | Municipal drainage/sewerage department and infrastructure information | Distinguish sewerage from stormwater; sewer network is not a substitute for the storm-drain layer |
| [VMC Rainfall Statistics sensor page](https://vmc.gov.in/RainFallLevelSensor.aspx) and [Water Level Statistics page](https://vmc.gov.in/WaterLevelSensor.aspx) | Municipal sensor readings are published through rainfall and water-level pages | Rainfall page exposes station labels and recent interval totals; snapshot reviewed here displayed data dated 2026-11-30, not 2026-12-07. Station coordinates, stable IDs and export method need confirmation; water-level page was inaccessible during this review. Not yet integrated or treated as Bhayli-local data |
| [Times of India, 25 Jul 2026](https://timesofindia.indiatimes.com/city/vadodara/rain-takes-a-breather-in-vadodara/articleshow/132613921.cms) and [1 Aug 2026](https://timesofindia.indiatimes.com/city/vadodara/rain-returns-emergency-response-mitigates-pain/articleshow/132776382.cms) | Reports 24 people evacuated from waterlogged areas in Bhayli (July report); later VMC pump deployment in Bhayli and Bil where stormwater drainage infrastructure was not yet complete | Added to the evidence register as area-level media reports. Neither story supplies exact street GPS, measured depth or a surveyed drain asset; do not geocode to the Bhayli centre |
| [GSDMA Vadodara District Disaster Management Plan 2024-25](https://gsdma.org/uploads/Assets/ddmp2024/vadodara-ddmp-202406202024042349171.pdf) | District hazard context, flood history, response roles and preparedness | Use for institutional and regional context; extract only study-area-relevant facts |
| [NRSC/ISRO rain-affected areas map, 28 Aug 2024](https://bhuvan-app1.nrsc.gov.in/disaster/usrtasks/flood/doc/GJ_2024_28_08_VAP.pdf) | Sentinel-1A rapid mapping for parts of Vadodara district, comparing RISAT-1A 20 May 2024 and Sentinel-1A 28 Aug 2024 | Potential event-validation lead, not yet a Bhayli flood polygon. The map includes standing water / very high moisture, is preliminary, has no ground verification and needs geospatial overlap assessment |
| [NRSC National Flood Vulnerability portal](https://bhuvan-app1.nrsc.gov.in/nfvas/) and [Bhuvan thematic services](https://www.nrsc.gov.in/nrscnew/Dataproducts_Thematic_overview.php?lang_code=en) | Topography, slope, drainage density, rainfall, waterbodies, flood vulnerability and historic waterlogging themes | Useful cross-checks; scale, dates, service terms and native download access must be checked before use |
| [NRSC CartoDEM product information](https://www.nrsc.gov.in/nrscnew/Dataproducts_Thematic_cartodem.php?lang_code=en) | CartoDEM 30 m and higher-resolution products subject to access policy | Potential independent terrain comparison; higher-resolution access may require eligibility/clearance. Do not assume it is openly downloadable |

### Cross-study rainfall and population

- [NASA GPM IMERG](https://gpm.nasa.gov/data/imerg): not yet acquired for this project. Use Final Run for retrospective event context and Early/Late only when their latency/quality is appropriate. Its roughly 0.1-degree grid is too coarse to resolve street-scale rainfall differences inside either study circle.
- [WorldPop](https://www.worldpop.org/): Bhayli acquired — Global2 R2025A constrained, 2025, 100 m, CC BY 4.0; exact project polygon estimate 73,123.52. Savar 2025 raster and API boundary total acquired successfully; revision-4 exact-segment N5 network-distance analysis is committed. Population grids are modelled estimates, not household counts.
- Savar's ASF Sentinel-1 catalogue search is complete: 11 unique IW GRD scenes cover the N5 landmark proxy, no scene was acquired on 6 October 2023, and two same-geometry pre/post candidates are listed. Scene download and classification remain outstanding. Bhayli Sentinel-1 acquisition search remains outstanding. A map or event bulletin is not a substitute for a locally clipped, date-stamped classification with reference imagery, permanent-water masking and uncertainty notes.

### Official drainage data acquisition leads

- **Vadodara Municipal Corporation:** its legacy city assessment describes citywide stormwater drains and natural *kaans*, but it is not a current Bhayli asset register. Current georeferenced drain, culvert, outfall, invert-level and maintenance records have not been obtained.
- **DWASA Savar Zone (SVR):** the May 2016 *Stormwater Drainage Master Plan for Dhaka City* identifies a Savar zone with 50 sub-catchments and 20 proposed projects. Its separate Annex-K zone GIS maps and Annex-B detailed basin/khal cross-sections are the priority acquisition targets. Obtain current as-built status before treating any proposal as existing.
- Request templates, exact study extents, minimum asset fields and intake QA are in `docs/DRAINAGE_DATA_ACQUISITION_PACKAGE.md`.

### Engineering-grade data still required

For a credible drainage and road-resilience assessment, prioritise: (1) drain/culvert centreline and asset ID; (2) inlet/outfall coordinates and receiving waterbody; (3) invert levels and vertical datum; (4) cross-section, material and condition; (5) pump/sluice/gate capacity and operating rules; (6) road and bridge deck levels, culvert openings and approach elevations; (7) dated rainfall and water-level observations; (8) geotagged flood depth/duration and road closure/opening times; and (9) facility operating status and population distribution. OSM tags and 30 m DEMs cannot supply these measurements by themselves.


## 11. Published road depth–speed relationship (method source)

- **Source:** Pregnolato et al. (2017), *The impact of flooding on road transport: A depth-disruption function*, Transportation Research Part D 55, 67–81. DOI: https://doi.org/10.1016/j.trd.2017.06.020.
- **Used for:** literature-transferred standing-water depth to vehicle-speed screening, not local hydrology or observed flood depth.
- **Evidence class:** method reference; derived scenario calculations remain `simulated_disruption`.
- **Status:** implemented in `frontend/src/FloodTransportModel.ts`; not locally calibrated. Equation, units, threshold, limitations and calibration gaps are documented in `docs/DEPTH_DISRUPTION_MODEL.md`.
- **Transferability warning:** the function synthesizes non-local evidence and is not a universal vehicle-safety or road-closure standard. Flow velocity is not represented. No rainfall-to-depth conversion is implemented.


## Independent validation source leads (reviewed 2026-12-11)

A source discovery and evidence-precision audit is maintained in data/validation/independent_validation_sources.json and documented in docs/INDEPENDENT_VALIDATION_AUDIT.md.

- Bangladesh BBS Population and Housing Census 2022 community/union series: official aggregate population benchmark; no local table downloaded or crosswalked to the project circle.
- DGHS Facility Registry: public government facility list with administrative filters and type/ownership/status fields; the public report supports an Excel export, but no Savar extract or point coordinates have been acquired.
- LGED public GIS: SAVAR selector and road, national-road, health-centre and community-clinic layers are visible; its user guide says shapefile download is not supported.
- RHD digital mapping: official major-road network and road-asset information; no feature-level local export acquired.
- Survey of India Gujarat village-boundary vector and Census India 2011 Vadodara PCA: official boundary/population leads; not yet acquired or reconciled to Bhayli TP-3/TP-4/project circle.
- Bharat Maps and Gram Manchitra Gujarat: official transport-layer and ArcGIS road-service leads; no road features downloaded or spatially compared.
- NIN-to-HFI and Vadodara district hospital directory: official facility identity/directory leads; neither is a complete geocoded Bhayli facility inventory.
- NRSC/ISRO Flood Affected Area Atlas 1998–2022 and Bhuvan Flood Hazard Zones: regional cumulative satellite-derived flood context; not event-specific local road evidence.

Savar's 6 October 2023 N5 event remains media-reported. Its ASF catalogue has 11 scenes covering the landmark proxy, zero acquisitions on the reported date and two unclassified same-geometry pre/post candidates. No image classification is available. Bhayli's 1 July 2019 TP-3/TP-4 report is recurring area-level context without a discrete event date. Nearby roads remain unconfirmed candidates. The separate 31 July 2019 Vadodara rainfall report is regional context only; its explicit road cutoff is at Undera.

Do not promote catalogue metadata, media landmarks, representative parcel anchors, terrain corridors or cumulative hazard layers to observed flood extents or road passability records.


### Administrative population crosswalk leads

- BBS 2022 U01 table: the structured Dhaka Division table lists 12 Savar union geocodes and population totals. The official BBS portal lists the Union Statistics and Community Series releases. No union polygons have been matched to the project circle, and Savar Paurashava/ward totals need separate handling.
- Census India 2011 PCA TV: Bhayli is explicitly listed as Bhayli (OG) Ward No. 0026 under Vadodara Municipal Corporation, location code 24 486 03898 802596 0026 (MDDS 519925). This is a whole-ward reference, not a TP-3/TP-4 or project-circle boundary. The downloadable PCA workbook and ward polygon remain to be acquired.


### Bhayli Sentinel-1 catalogue result (2026-12-11)
ASF returned five unique Sentinel-1A IW GRD scenes intersecting the Bhayli project boundary across two report-context windows: 2 July and 14 July (early-monsoon publication context), then 26 July, 31 August and 12 September 2019 (regional 31 July rainfall context). All share descending path 34/frame 518/VV+VH. There are zero acquisitions on 31 July, and the first later scene is 31 days afterwards. No imagery was downloaded or classified; the TP-3/TP-4 article still has no discrete event date.
