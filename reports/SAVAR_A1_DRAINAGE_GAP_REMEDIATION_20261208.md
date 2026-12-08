# Savar A1 — drainage, rainfall, event evidence and access remediation

**Updated:** 2026-12-08  
**Priority:** A1 — Savar, Bangladesh  
**Repository:** `bhavyatuhin/wfeo`, branch `main`  
**Purpose:** Record the work actually executed, measured outputs, limitations and external evidence still required.

## Executive status

The remote research pipeline has now generated and committed the following Savar A1 evidence streams:

1. Explicitly tagged OSM drainage candidates, separately from general waterways.
2. A 2 km buffered drainage-candidate inventory and proximity-ranked field-survey register.
3. A source-separated 6 October 2023 event evidence register.
4. Hourly ECMWF IFS model rainfall context for 1–10 October 2023.
5. An ASF Sentinel-1 GRD scene catalogue and repeat-geometry pre/post candidate pairs.
6. A revision-4 WorldPop population-weighted network-distance stress test using the exact 111.083 m hypothetical N5 segment closure.
7. A field-validation protocol and a specific BWDB SW69 historical-data request.

The machine-readable run and output register is `data/manifests/savar_a1_pipeline_status.json`; it records workflow IDs, the exact source PBF checksum, current network inventory, revision-5 access metrics and evidence limits.

These close several data engineering and reproducibility gaps. They do **not** close the physical validation gap: no verified municipal drain inventory, BWDB historical readings, downloaded/classified Sentinel-1 flood image, field survey, or measured street-water depth has been obtained. Those require agency access, licensed data access, or on-site observation. The project does not manufacture substitutes for them.

## 1. Drainage evidence — executed

### 1.1 Explicit-tag extraction

Updated `scripts/extract_waterways.py` to extract a separate `drainage_assets.geojson` layer only where OSM tags explicitly indicate:

- `waterway=drain` or `waterway=ditch`
- a positive `culvert=*` value
- `tunnel=culvert`
- `man_made=pipeline` with water, stormwater or rainwater substance

Each record retains OSM identifiers, geometry, version/timestamp where available, candidate type and inclusion tags. The code does not infer a drain from mere proximity to a road, waterway or terrain flow path.

### 1.2 Results inside and around the project boundary

The current extraction reports:

| Metric | Result |
|---|---:|
| OSM hydrology features loaded from the regional extract | 487 |
| Waterway features clipped to the project boundary | 7 |
| Waterbody features clipped to the project boundary | 84 |
| Explicit drainage candidates inside the project boundary | 2 |
| Total explicit drainage candidates in the 2 km buffered transport context | 13 |
| Buffered candidates tagged as drains | 8 |
| Buffered candidates tagged as culverts | 3 |
| Buffered candidates tagged as ditches | 2 |
| Candidates inside / outside the project boundary | 2 / 11 |
| Nearest candidate to the reported N5 event-landmark proxy | 1,113.243 m |
| Candidates within 1 km of that proxy | 0 |

**Interpretation:** the current OSM data has very sparse explicit drainage mapping around the reported N5 event landmark. It does not establish that drains are physically absent. It does not establish that the mapped assets connect to the reported waterlogging location. The nearest-candidate distance is measured to a media-landmark proxy, not a surveyed flood point.

The new field-priority file is `data/processed/savar/transport_network/savar_drainage_candidate_field_priority_2km.csv`. It ranks candidate inspection locations by proximity and boundary status only; it is not a verified asset register.

### 1.3 Reproducibility and tests

- Script root is resolved relative to the repository rather than a hard-coded Windows path.
- `--study savar|bhayli|both` permits independent study execution.
- Unit tests cover explicit and negative OSM tag cases.
- The GitHub Actions extraction workflow completed successfully (run 47905992652).
- The backend CI run after the test-format correction completed successfully (run 48031598816).

## 2. Event evidence and rainfall — separated correctly

### 2.1 Media-reported event facts

The 6 October 2023 Dhaka Tribune report describes waterlogging across Savar/Ashulia, overflowing drains, and disrupted traffic on the Dhaka–Aricha Highway near the Mushroom Development Institute/Savar bus-stand landmark. It separately describes knee-deep water on the Tongi–Ashulia–EPZ Road.

The knee-deep statement is **not** assigned to the N5 landmark. The article does not provide a surveyed event polygon or a measured N5 water depth. Source records and interpretation rules are in `data/raw/savar/event_evidence_2023.json`.

### 2.2 Secondary BMD-attributed rainfall reports

The Business Standard reported 65 mm for Dhaka over the 24 hours ending 06:00 on 6 October and 80 mm over 18:00 on 5 October to 18:00 on 6 October, attributing the figures to BMD. The accumulation windows overlap. Neither figure is assigned to Savar or to the N5 location, and they are not summed.

### 2.3 ECMWF IFS gridded rainfall

Acquired and committed `data/raw/savar/open_meteo_ecmwf_ifs_rainfall_2023-10.json` for 1–10 October 2023, hourly, Asia/Dhaka.

All five nominal sample coordinates (centre/north/south/east/west) resolve to the **same** approximately 9 km model grid cell at 23.86643 N, 90.28571 E. They are not five independent rainfall observations.

| Local date | Modelled precipitation |
|---|---:|
| 4 October | 29.0 mm |
| 5 October | 58.1 mm |
| 6 October | 45.9 mm |
| 7 October | 42.8 mm |

The largest reported hourly precipitation value is 16.0 mm at 01:00 local on 7 October. These are model estimates, not gauge readings. They provide regional storm chronology only; they are not design rainfall, street-scale rainfall, flood depth or a calibrated hydrologic input.

Official model documentation: https://open-meteo.com/en/docs/historical-weather-api

## 3. Sentinel-1 event-scene availability — catalogue completed, classification blocked

The ASF catalogue query returned 11 unique Sentinel-1 IW GRD scenes whose footprints cover the N5 event-landmark proxy:

- 6 pre-event scenes and 5 post-event scenes.
- No scene acquisition on the reported event date, 6 October 2023.
- Two same-geometry candidate pairs:
  - 2 October → 14 October 2023 (ascending, path 114, frame 71).
  - 5 October → 17 October 2023 (descending, path 150, frame 511).

The second pair has a pre-event acquisition one day before the reported event, but its post-event acquisition is 11 days after. The first pair's post-event acquisition is eight days after. Transient urban inundation may have receded by then.

Catalogue files:
- `data/raw/savar/sentinel1_catalog_2023-10.json`
- `data/processed/savar/sentinel1_scene_pair_candidates_2023-10.json`

**No flood classification is claimed.** Scene downloads, radiometric calibration, terrain correction, speckle filtering, orbit/incidence-angle consistency checks, urban layover/shadow review and independent validation remain necessary. ASF scene metadata is not a flood map.

## 4. Population-weighted network access — revision 5 executed

The Savar analysis (revision 5) uses the 2025 WorldPop Global2 R2025A constrained 100 m population estimate and a 2 km buffered OSM driving network rebuilt from the Bangladesh PBF. The current inventory contains 13,993 road segments across 1,523 OSM ways, 13,041 road nodes, 98 mapped healthcare-related features (21 hospitals/clinics and 72 pharmacies, with other tagged services), 29 waterways and 308 waterbodies. The closure is restricted to the exact OSM segment on way `384957857`, between nodes `5619406354` and `2987573545`, with measured network length 111.083 m. It is a hypothetical stress test, not an observed flood closure.

| Metric | Result |
|---|---:|
| WorldPop estimated population within the project boundary | 362,679.87 |
| Population-weighted people with baseline directed route to mapped healthcare-related feature | 362,598.39 |
| Baseline population-weighted amount in disconnected road component | 81.48 |
| Newly unreachable population after hypothetical N5 closure | 0 |
| Population-weighted people with longer nearest pharmacy route | 518.50 |
| Population-weighted people with longer nearest hospital/clinic route | 0 |
| Population-weighted mean nearest healthcare-related network distance | 768.15 m |
| Population-weighted median cell-to-road snap | 27.01 m |
| Population-weighted 90th percentile cell-to-road snap | 65.88 m |
| Maximum cell-to-road snap | 252.20 m |

The pharmacy group has a very small weighted mean detour (0.274 m); 518.50 population-weighted people have a longer nearest-pharmacy route, but no nearest hospital/clinic route changes. The graph has 71 unique healthcare seed nodes. The road-node coordinate audit found zero nodes with coordinate spread above 1 m (maximum recorded spread 0 m). The combined nearest-healthcare result changes for no population cells because a different mapped facility can remain the nearest option. This is a useful finding: the single-segment stress test does not demonstrate a large loss of healthcare accessibility under this particular network model.

Caveats:
- WorldPop values are modelled estimates, not census households.
- OSM facility points are not verified public entrances, service status or capacity.
- Network distances are not travel times.
- Some population cells have long road snaps; the maximum is 252.20 m.
- 81.48 population-weighted people remain disconnected in the baseline graph; this may reflect incomplete OSM topology, not real-world isolation.
- The current OSM snapshot does not reconstruct the October 2023 road or facility network.
- The 2 km road buffer may omit longer external routes.
- The closure is hypothetical and does not establish flood exposure or actual road closure.

Primary result: `data/processed/savar/engineering/population_weighted_access_v1/population_access_metrics.json`.

## 5. Terrain and drainage-connectivity limitations

The Savar terrain screening uses a 30 m Copernicus DEM, D8 flow direction/accumulation and four depression-conditioning sensitivities. The number of contributing-area cells changes substantially between conditioning assumptions. The outputs are topographic screening products, not a hydraulic model.

The 30 m DEM cannot resolve narrow roadside drains, culverts, kerbs, road crowns, small embankments or urban microtopography. A DEM-derived flow path is not a surveyed drain or a verified hydraulic connection.

FABDEM V1-2 was identified as a potentially useful bare-earth comparison product, but has **not** been acquired. The University of Bristol dataset page states CC BY-NC-SA 4.0. Review the non-commercial/share-alike conditions before using or redistributing it in the competition. A 30 m comparison would still not replace field survey.

### 5.1 Reported N5 landmark versus existing terrain screens

The existing event-context table places the media-landmark reference at approximately 23.850398 N, 90.258393 E. Its nearest screening features are:

| Existing screen | Distance from landmark proxy |
|---|---:|
| Sensitive 10 ha terrain-derived road corridor | 278.5 m |
| Stable 10 ha terrain-derived road corridor | 1,830.1 m |
| Sensitive 100 ha terrain-derived road corridor | 925.0 m |
| Stable 100 ha terrain-derived road corridor | 1,830.1 m |
| Nearest mapped OSM waterway | 1,163.2 m |

These distances show that the reported N5 landmark is closer to some terrain-derived screening corridors than to the more persistent/stable screening layers. They do not prove the road flooded, that a terrain path reaches the road, or that the mapped waterway is hydraulically connected. The source CSV is `data/processed/savar/observed_flood_evidence/n5_event_terrain_context.csv`.

## 6. River-stage boundary condition — request prepared, readings not acquired

BWDB station SW69 is a tidal water-level station on the Dhaleswari River near Savar. Its station metadata is georeferenced, but the actual October 2023 observations are not in the repository. A river-stage series would provide receiving-water boundary context only; it is not a street-water or drain-level sensor.

A complete request specification is committed at `docs/requests/BWDB_SW69_DATA_REQUEST.md`, including the event window, required datum/quality metadata, portal links and a draft email. No account has been created and no fee has been paid.

## 7. Field-validation protocol

`docs/SAVAR_A1_FIELD_VALIDATION_PROTOCOL.md` and the blank CSV templates define evidence classes, drainage asset observations, road passability observations, flood incident records, GPS accuracy and safety rules. No field observations are claimed.

The first field priorities are:
1. N5 / Dhaka–Aricha Highway near the Mushroom Development Institute and Savar bus stand.
2. The separate Tongi–Ashulia–EPZ Road locations described by the media report.
3. The 13 buffered OSM drainage candidates, with two within the project boundary.
4. Road/waterway intersections, candidate culverts and outfalls.
5. Healthcare access points with longer snap distances.

Record exact coordinates and time. Do not infer water depth, invert level, capacity, flow direction, blockage or asset connectivity.

## 8. Remaining A1 blockers — external evidence required

| Blocker | Why remote processing cannot close it | Required evidence |
|---|---|---|
| Municipal drainage inventory | OSM mapping is sparse and not authoritative | Savar Pourashava / relevant drainage authority asset GIS, as-built plans, drain/culvert/outfall/pump inventory |
| Drainage connectivity and capacity | No dimensions, invert elevations or verified upstream/downstream links | Surveyed cross-sections, invert levels, outfall destination, condition and operational records |
| River boundary condition | BWDB station metadata is not the observation series | SW69 historical water levels with datum, interval, flags and station history |
| Local rainfall observation | 9 km model grid and regional media reports are not a local gauge | BMD station identity/coordinates and hourly record for the event window |
| Observed flood footprint | No event-date Sentinel-1 acquisition; pre/post pairs are separated by days | Downloaded SAR scenes, documented processing and independent local validation; accept that transient flood may not be detectable |
| Terrain vertical accuracy | Global 30 m DEM specifications do not validate local road/drain elevations | Survey of Bangladesh / NSDI topographic sheets and nearby MSL control points (coverage request prepared), plus benchmarked GNSS/level survey and cross-sections at critical low points |
| Road passability and facility entrances | OSM geometry does not prove physical access | Field-verified road status, entrance coordinates and service status |

## 9. Next sequence

1. Submit the prepared SW69 request and obtain primary water-level observations and datum metadata.
2. Request municipal drainage and road-asset GIS/as-built drawings from the responsible local authority.
3. Obtain and classify the two best Sentinel-1 candidate pairs if accessible; if transient inundation is not captured, document that negative result rather than manufacture a flood extent.
4. Conduct a targeted field survey using the committed protocol and blank registers.
5. Add a common-grid DEM comparison only after confirming the FABDEM licence is compatible with the competition and project use.
6. Re-run the network model with verified entrances, road closures and external links; keep the hypothetical closure scenario clearly separate from observed evidence.

## 10. Source and licence notes

- OSM: © OpenStreetMap contributors; ODbL 1.0.
- WorldPop Global2 R2025A: CC BY 4.0; DOI 10.5258/SOTON/WP00839.
- Open-Meteo: data licensed CC BY 4.0; cite Open-Meteo and the ECMWF IFS model.
- ASF Sentinel-1: catalogue metadata is not the SAR imagery; verify applicable NASA/ASF data citation and terms for downloaded products.
- FABDEM V1-2: University of Bristol, CC BY-NC-SA 4.0; not acquired.
- BWDB: confirm data-use and redistribution conditions when responding to the prepared request.



## 11. Repository data integrity verification

The full Git LFS/data-integrity audit completed successfully on 8 December 2026 (GitHub Actions run [48033954644](https://github.com/bhavyatuhin/wfeo/actions/runs/48033954644)). It audited the repository snapshot after the revision-5 Savar population outputs and A1 pipeline manifest were committed:

- 338 tracked data files inventoried.
- 142/142 Git LFS objects hydrated and verified against declared size and SHA-256.
- 196 ordinary data files hashed.
- Zero unhydrated LFS objects, zero hash mismatches, zero size mismatches and zero missing working-tree files.
- Strict integrity check passed.

The generated inventory and duplicate review are committed under `reports/data_audit/`. The workflow now runs automatically when `data/**` changes, as well as on manual dispatch and audit-code changes. This verifies file integrity, not scientific validity, positional accuracy, licence compatibility or engineering fitness.
