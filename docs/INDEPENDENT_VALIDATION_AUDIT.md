# Independent validation evidence audit — Savar and Bhayli

**Audit date:** 11 December 2026  
**Scope:** source discovery, event chronology, spatial precision and readiness for independent validation  
**Status:** limited independent evidence; no local satellite flood classification

## Executive finding

The current research pipeline is reproducible as a modelled road-accessibility and network-stress analysis, but it is **not yet independently validated against event-scale flood extents or observed road passability** in either study area.

The audit found useful official source routes for population, facilities, roads and boundaries. None of the external vector/raster datasets in the source register has yet been acquired and spatially matched to the project-defined circles. The existing WorldPop and OSM layers remain model inputs, not independent validation data.

The event evidence is materially different between the two studies:

- **Savar:** a media report gives a calendar date and names the N5 location where waterlogging disrupted vehicle movement. The point is a mapped landmark proxy, not surveyed event GPS. ASF catalogue metadata shows 11 Sentinel-1 scenes intersecting that proxy, but none was acquired on 6 October 2023. Two same-geometry pre/post scene pairs are candidates only; no imagery was downloaded or classified.
- **Bhayli:** the 1 July 2019 article describes recurring early-monsoon waterlogging in Vasna-Bhayli TP-3 and TP-4. Its publication date is **not** an event date. The two points in the existing GeoJSON are representative RERA parcel anchors, not event GPS. Nearby road segments remain unconfirmed candidates. A separate 5 August 2019 article mentions Bhayli among peripheral areas affected after heavy rain on 31 July, but the explicit road-cutoff example in that article is at Undera, not a TP-3/TP-4 road.

The audit deliberately does not convert these reports into flood polygons, road closure records, depths or satellite detections.

## 1. Event evidence and spatial precision

### Savar — reported N5 waterlogging, 6 October 2023

The Dhaka Tribune report describes waterlogging and disrupted vehicle movement near the Mushroom Development Institute / Savar bus stand on the Dhaka–Aricha Highway (N5). The committed location is a point at the mapped landmark, not an event GPS coordinate. The nearest OSM N5 centerline reference is approximately 57 m away; that offset is a cartographic reference, not a measured flood boundary.

The local ASF Sentinel-1 inventory contains:

| Catalogue check | Result |
|---|---:|
| Unique IW GRD scenes | 11 |
| Scene footprints covering the landmark proxy | 11 |
| Acquisitions on reported local date, 6 Oct 2023 | 0 |
| Same-geometry pre/post candidates | 2 |

Candidate pairs:

- Ascending, path 114, frame 71: 2 October to 14 October 2023; post-scene is 8 days after the reported date.
- Descending, path 150, frame 511: 5 October to 17 October 2023; post-scene is 11 days after the reported date.

These are catalogue metadata matches only. Calibration, incidence-angle consistency, local rainfall chronology, tide, urban layover/shadow and actual water persistence have not been assessed. A short-lived waterlogging event could have receded before either post-event acquisition. No SAR imagery has been downloaded, radiometrically calibrated, classified or compared to road links. There is no observed inundation polygon or measured N5 water depth in the repository.

**Supported claim:** media-reported vehicle disruption associated with waterlogging near the N5 landmark on 6 October 2023.

**Not supported:** exact flooded road footprint, water depth, closure duration, satellite-observed inundation, or a hydraulic cause.

Source: [Dhaka Tribune — People suffer as heavy rain causes waterlogging in Savar, Ashulia](https://www.dhakatribune.com/bangladesh/327241/waterlogging).

### Bhayli — recurring TP-3/TP-4 waterlogging context, 2019

The Times of India article was published on 1 July 2019 and says residents in Vasna-Bhayli TP-3 and TP-4 were suffering waterlogging at the beginning of the monsoon, with incomplete drainage infrastructure cited as context. It does not state a discrete flood date, exact road, depth, duration or surveyed extent.

The ASF Sentinel-1 catalogue was queried for 15 June–15 July 2019 (publication-context window) and 24 July–15 September 2019 (regional 31 July rainfall-context window). Five unique Sentinel-1A IW GRD scenes intersect the project boundary, all on descending path 34 / frame 518 / VV+VH: 2 July, 14 July, 26 July, 31 August and 12 September. There were zero acquisitions on 31 July. The first later acquisition was 31 August, 31 days after the regional rainfall date. This is catalogue availability only; no imagery was downloaded or classified, and the TP-3/TP-4 report still has no discrete event date.

The two point geometries in the repository reference representative RERA parcels (TP-3 FP-118 and TP-4 FP-134). They are not event GPS. Five nearby/terrain-screened road geometries are investigation candidates; all remain explicitly marked not_confirmed_flooded.

A separate Times of India report published on 5 August 2019 describes heavy rain on 31 July and names Bhayli among peripheral areas facing waterlogging. However, the explicit road cutoff described in the article is at Undera. It cannot be transferred to Bhayli or to TP-3/TP-4.

A September 2019 citizen/advocacy annexure contains a city-level Vadodara waterlogging map and photographs described as based on photographic survey, ground-truthing and Google Earth. Its own text says the map does not accurately represent the true extent of all waterlogged/flooded areas. The mapped labels do not establish a TP-3/TP-4 flooded road and the map has not been digitised or spatially matched here.

**Supported claim:** recurring area-level waterlogging was reported in TP-3/TP-4 in the early 2019 monsoon; Bhayli was also named in a separate regional report after 31 July rainfall.

**Not supported:** a dated TP-3/TP-4 flood event, any specific flooded road, a road closure, measured depth, or a georeferenced local inundation polygon.

Sources:
- [Times of India — After downpours, deluge of woes in developing areas (1 July 2019)](https://timesofindia.indiatimes.com/city/vadodara/after-downpours-deluge-of-woes-in-developing-areas/articleshow/70015980.cms).
- [Times of India — Fast-growing areas sink faster, thanks to poor infrastructure (5 August 2019)](https://timesofindia.indiatimes.com/city/vadodara/fast-growing-areas-sink-faster-thanks-to-poor-infra/articleshow/70527443.cms).
- [Vadodara post-31 July 2019 waterlogging map annexure](https://counterviewfiles.wordpress.com/wp-content/uploads/2019/09/annexure-b-waterlogging-and-flooding-in-vadodara-post-31-july-2019.pdf).

## 2. Independent source inventory

The machine-readable register is data/validation/independent_validation_sources.json; the generated CSV is data/processed/independent_validation_audit_v1/independent_source_registry.csv.

| Validation target | Independent source lead | Current availability | What it can validate |
|---|---|---|---|
| Savar population | [BBS Population and Housing Census 2022](https://pcs.icms.gov.bd/) community/union series | Official portal verified; no local table downloaded | Administrative aggregate benchmark after a union/ward crosswalk; not direct validation of a 100 m raster |
| Savar facilities | [DGHS Facility Registry](https://hris.mohfw.gov.bd/public/facility-registry/) plus [Savar Upazila administration](https://savar.dhaka.gov.bd/pages/static-pages/6995a0c935ce18e1c078bdc8) | One coordinate-bearing DGHS profile and a separate DGHS facility-head dashboard entry captured; historical Upazila page provides aggregate counts only; complete filtered export not archived | Candidate identity/location and historical inventory cross-check only; one OSM point remains 87.68 m from DGHS coordinate and pending |
| Savar roads/health centres | [LGED public GIS](https://gis.lged.gov.bd/Map/Public/published-map) | Public map verified; SAVAR and road/health layers visible; user guide says shapefile download is not supported | Visual/attribute check of LGED roads, national roads, health centres and community clinics; vector-level comparison needs provider access |
| Savar national roads | [RHD digital mapping tool](https://eservices.rthd.gov.bd/live_rhd_road_distance.php) | Official interactive tool verified; no local vector snapshot acquired | Major-road classification, condition and maintenance context; geometry export remains unconfirmed |
| Bhayli boundaries | [Survey of India Gujarat village-boundary vector](https://surveyofindia.gov.in/documents/GUJARAT.zip) | Official download link verified; archive not acquired | Independent village boundary and code crosswalk; project circle and TP scheme boundaries may differ |
| Bhayli roads | [Bharat Maps / Gujarat State GIS](https://stategisportal.nic.in/stategisportal/Home/State/24) and [Gram Manchitra Gujarat road service](https://www.grammanchitragis.nic.in/grammanchitra/rest/services/NICAI/Gujarat/MapServer/layers) | Official map/service metadata verified; no features queried or downloaded | Potential independent road geometry check; scale, date, coverage and positional accuracy still need inspection |
| Bhayli population | [Census of India 2011 Vadodara PCA](https://censusindia.gov.in/nada/index.php/catalog/6677) | Official catalogue verified; no spreadsheet downloaded | Older village/town/ward aggregate benchmark after exact Bhayli unit and boundary crosswalk |
| Bhayli facilities | [NIN-to-HFI](https://nin.nhp.gov.in/index.php) and [Vadodara district hospital directory](https://vadodara.nic.in/public-utility-category/hospitals/) | Official documentation/directory verified; no Bhayli extract or geocoded list | Facility identity/classification checks; not a complete local geospatial inventory or capacity register |
| Gujarat flood history | [NRSC/ISRO Flood Affected Area Atlas, 1998–2022](https://www.nrsc.gov.in/nrscnew/assets/pdf/DMSP/Releasefloodaffectedareaatlas_sba_2023.pdf) and [Bhuvan Flood Hazard Zones](https://bhuvan-app1.nrsc.gov.in/disaster/usrtasks/flood_hz/flood_hz.php) | Official products/portals verified; digital layers not acquired | Regional historical flood context only after obtaining actual layers and source event dates; cumulative hazard is not event-specific road validation |

The official NRSC atlas is cumulative: it combines major flood/cyclone inundation mapped from multi-date satellite imagery acquired during 1998–2022. NRSC notes that mapped extent depends on satellite overpass availability, that some flash floods may be missed, and that permanent water and other land classes are excluded. It is not a ready-made 31 July 2019 Bhayli event polygon.



### Census geography findings added 11 December 2026

- BBS Population and Housing Census 2022 includes a Dhaka Division U01 union table with BBS geocodes and population totals for 12 Savar unions. BBS's official site lists the 2025 Union Statistics and Community Series products. A structured mirror of the U01 table was reviewed, but the official workbook and compatible union polygons have not yet been archived or joined. These are aggregate benchmarks only; the Savar project circle may lie within Savar Paurashava and cannot be compared directly with a rural union total.
- Census of India 2011 PCA TV explicitly lists **Bhayli (OG) Ward No. 0026** under Vadodara Municipal Corporation, location code **24 486 03898 802596 0026** (rural MDDS code 519925). The downloadable PCA workbook contains population fields, but it has not been extracted and the ward polygon has not been acquired. This ward is not automatically equivalent to Bhayli TP-3/TP-4 or the project circle.
- Survey of India Gujarat village boundaries therefore remain a candidate source only; the 2011 Census identifies Bhayli as an urban outgrowth ward, so a village polygon must not be assumed to match it.

## 3. Scientific pipeline audit

| Pipeline element | Current evidence class | Audit finding |
|---|---|---|
| WorldPop 100 m demand | Modelled population | Appropriate as modelled demand weights; not census truth. BBS 2022 and Census India 2011 are potential aggregate benchmarks, not yet spatially reconciled. |
| OSM roads and healthcare | OSM-mapped context | Useful reproducible base; independent completeness and positional accuracy remain untested. No official road passability, condition or closure status. |
| Road topology/directionality | Model-derived from OSM tags | Directed graph and conservative endpoint checks are implemented. Official road-network comparison remains outstanding. |
| Free-flow travel times | Model assumptions | Indicative road-class/maxspeed proxy; not observed journey time or emergency response time. No local traffic calibration. |
| Healthcare accessibility | Model-derived | Nearest mapped healthcare feature, not a verified facility inventory or service-capacity model. |
| Edge-disjoint redundancy | Model-derived topological metric | Physical-road-edge disjointness is not hazard independence. Parallel arcs, common bridge/floodplain exposure and shared junctions can still fail together. |
| Road criticality | Model-derived independent link failures | Top-candidate screen and hypothetical link removals are not observed disruptions or flood-conditioned failure probabilities. |
| Intervention scenarios | Hypothetical | Candidate straight-line connectors and speed improvements require geographic, land, traffic, drainage and engineering verification; no cost or feasibility ratings are asserted. |
| Flood evidence | Media-reported/context and catalogue metadata | No event-specific classified flood raster or verified road-passability observation currently supports local hazard calibration. |

## 4. Reproducible audit outputs

Run the following command from the repository root:

    uv run python scripts/audit_independent_validation_evidence.py

Outputs:

- independent_validation_audit.json — study-separated event status, validation checks and source hashes.
- event_evidence_register.csv — machine-readable event chronology and evidence precision.
- independent_source_registry.csv — independent source availability and limitations.
- event_evidence_context.geojson — point proxies only; no candidate road is drawn as a flooded road.
- independent_validation_report.md — generated summary.

The script fails closed if Savar catalogue counts disagree, if the Bhayli publication date is represented as an event date, or if any nearby Bhayli road candidate is promoted to confirmed flood evidence.

## 5. Next acquisition and validation gates

1. Obtain a Savar-filtered DGHS facility extract and confirm whether coordinates or authoritative location codes are available; reconcile names/types/active status against OSM without assuming either list is complete.
2. Request or obtain feature-level LGED/RHD road and public-health layers for Savar; retain source date, schema, CRS, licence and geometry quality.
3. Download BBS 2022 Savar community/union tables and construct an explicit administrative-boundary crosswalk before comparing totals with WorldPop.
4. Acquire Survey of India Gujarat village boundaries, Census 2011 Vadodara PCA and the queryable Gram Manchitra road layer; verify Bhayli village/TP-3/TP-4 relationships before spatial matching.
5. Obtain an authoritative Vadodara facility list and compare with OSM; do not treat the district's short hospital directory as exhaustive.
6. Retrieve NRSC/NDEM spatial layers and preserve original event dates, satellite acquisition dates, scale and exclusions.
7. The ASF Sentinel-1 archive has now been queried for the Bhayli report contexts. The 31 July regional date has no same-day scene and the first later scene is 31 days after. Do not treat these as an event pair; any future imagery analysis must first establish a discrete local event date, then download, calibrate, terrain-correct, classify and independently check suitable scenes.
8. Obtain timestamped road-level field/agency observations (depth, passability, location accuracy and vehicle class) before fitting a local depth-speed or closure model.

No satellite water detection, modelled terrain corridor, or media landmark alone proves a road was impassable. Observed flood extent, road passability and emergency access must remain separate evidence variables.
