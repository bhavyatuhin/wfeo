# Independent evidence validation audit

Generated: 2026-12-12T09:40:23.184849+00:00

**Status:** limited_independent_evidence; no local satellite flood classification.

## Savar

- 6 October 2023 media report: waterlogging disrupted vehicular movement near the Mushroom Development Institute on N5.
- The event point is a mapped landmark proxy; the nearest OSM road reference is not a surveyed flood point.
- ASF catalogue: 11 scenes intersect the landmark proxy, 0 on the reported date, and 2 same-geometry pre/post candidates (catalogue metadata only).
- No SAR imagery was downloaded or classified; no flood polygon or road-surface depth is available.

## Bhayli

- 1 July 2019 is the publication date of an area-level report about recurring early-monsoon waterlogging in TP-3/TP-4, not a discrete event date.
- Two representative parcel anchors are not event GPS; nearby OSM road segments remain unconfirmed candidates.
- A separate 5 August 2019 report mentions heavy rain on 31 July and Bhayli among affected peripheral areas, but its explicit road-cutoff example is at Undera.
- No local event-specific satellite classification or road closure geometry is available.
- Bhayli ASF catalogue: 5 scenes across two report-context windows; 0 on 31 July; first later scene is 31 days after that regional date. Catalogue only, not classified.

## Independent source availability

| Source | Status | Best use |
|---|---|---|
| OpenStreetMap roads and healthcare features | acquired_model_input | Baseline model input and source of mapped candidate facilities/roads. |
| WorldPop Global2 R2025A constrained population, 100 m | acquired_model_input | Demand weights in baseline access and resilience analysis; not independent census validation. |
| ASF Sentinel-1 GRD catalogue for Savar October 2023 | catalogue_acquired_imagery_not_downloaded | Scene availability screening only. The nearest post-event acquisitions are 8 and 11 days after 6 October 2023. |
| UNOSAT Sentinel-1 Flood AI Monitoring Dashboard Bangladesh, 7 August 2023 | product_verified_not_event_matched_or_acquired | Potential broader seasonal context only; not the 6 October 2023 Savar event. |
| NASA OPERA DSWx-S1 Bangladesh floods August 2024 prototype | product_verified_not_event_matched_or_acquired | Potential product-method reference only; not the 2023 Savar event. |
| Bangladesh Population and Housing Census 2022 — community/union series | official_portal_verified_not_downloaded | Potential independent administrative aggregate benchmark after matching the BBS 2022 geocodes to compatible union/ward polygons. It cannot directly validate a project-defined circular study area. |
| DGHS Facility Registry | official_public_registry_and_excel_export_verified_not_extracted | A filtered Savar extract can independently cross-check facility names, IDs, types, ownership, administrative location and active flag against OSM. Exported Excel can be archived with date/hash; separate geocoding or coordinates are needed for spatial matching. |
| LGED public GIS portal — Savar road and health layers | public_map_verified_vector_export_not_available_in_user_guide | High-value independent visual/attribute cross-check for rural roads and public health facilities in Savar. |
| Roads and Highways Department online road network and digital mapping | official_interactive_tool_verified_vector_export_not_confirmed | Potential independent check for major-road geometry/classification and road asset metadata. |
| Survey of India Village Boundary Database — Gujarat vector data | official_download_link_verified_not_acquired | Potential independent Gujarat boundary reference only after checking whether its village coverage represents Bhayli (OG) Ward 26; the 2011 PCA identifies Bhayli as a municipal outgrowth ward, so a village polygon must not be assumed to match. |
| Bharat Maps / Gujarat State GIS transport layers | official_map_service_verified_not_acquired | Potential independent road and administrative reference for Bhayli. |
| Gram Manchitra Gujarat ArcGIS road service | public_queryable_service_discovery_only_not_queried | Potential high-value feature-level independent road geometry comparison after layer ID, coverage, metadata and licence are checked. |
| Census of India 2011 Primary Census Abstract — Vadodara district village/town/ward tables | official_catalogue_verified_not_downloaded | Potential independent 2011 population benchmark for the complete Bhayli (OG) Ward 26 unit after obtaining its compatible ward polygon. It is not the same geography as TP-3/TP-4 or the project circle. |
| National Identification Number to Health Facility of India (NIN-TO-HFI) | official_registry_documentation_verified_not_extracted | Potential facility identity and administrative classification check for India. |
| Vadodara district official hospital directory | official_directory_verified_not_extracted | Potential positive-control check for named major hospitals; not a complete local inventory. |
| NRSC/ISRO Flood Affected Area Atlas of India, 1998–2022 | official_product_verified_digital_layers_not_acquired | Potential regional historical flood context for Gujarat; only usable locally after the actual spatial layer and source event dates are obtained. |
| NRSC/Bhuvan Flood Hazard Zones, historical 1998–2019 | official_portal_verified_not_acquired | Potential regional hazard-frequency context, not event-specific road validation. |
| Vadodara post-31 July 2019 waterlogging and flooding map annexure | document_discovered_not_spatially_digitised | Secondary contextual evidence for Vadodara 2019 only after geographic inspection; no road segment digitized. |
| TOI report on recurring waterlogging in Vasna-Bhayli TP-3 and TP-4 | media_source_reviewed_not_field_verified | Chronology/context only; not a road-level flood observation. |
| TOI report on heavy-rain impacts in Vadodara peripheral areas | media_source_reviewed_not_spatially_matched | Regional event chronology only; do not map as a Bhayli road closure. |
| UNOSAT Sentinel-1 Flood AI Monitoring Dashboard Bangladesh, 27 August 2024 | product_verified_not_event_matched_or_acquired | Different event; not a substitute for Savar October 2023 evidence. |
| ASF Sentinel-1 GRD catalogue for Bhayli 2019 report contexts | catalogue_acquired_imagery_not_downloaded | Archive availability screening only. The TP-3/TP-4 article has no discrete event date; the 31 July date is regional context, not a confirmed local road event. The first later scene is 31 days after that regional date, too late to assume transient waterlogging was present. |
| BBS Population and Housing Census 2022 — U01 Dhaka Division union households and population by age group | structured_mirror_reviewed_not_archived_locally | Potential independent population benchmark for the 12 rural unions after joining the exact BBS geocodes to compatible boundaries; not a direct benchmark for the project circle. |
| DGHS Facility Registry — Savar Upazila Health Complex single profile | single_official_profile_record_captured_2026-12-12 | Candidate-level identity/location cross-check against OSM node 2332686519. DGHS facility-head dashboard independently corroborates the named facility within the same health authority; the OSM-to-registry point separation is approximately 87.68 m and the match remains pending. |
| Savar Upazila official administrative area page — historical facility counts | official_admin_page_historical_count_context_not_current_inventory | Historical administrative cross-check for registry category coverage and inventory completeness only; it cannot identify or geolocate individual facilities. |
| National Health Mission — Gujarat 24x7 Primary Health Centre list | official_directory_entry_reviewed_not_geocoded | Independent official name/type/admin-area evidence for a candidate PHC to compare against the generic OSM Primary Health Centre node in the Bhayli buffered extract. |
| NABH accreditation scope — Sterling Cancer Hospital, Bhayli | accreditation_document_reviewed_not_live_status | Independent institution-name, Bhayli address and accredited clinical-scope cross-check for the OSM node named Sterling Cancer Hospital (node 7866013225). |
| HWBF Vadodara empanelled hospital list | government_hosted_directory_entry_reviewed | Separate government-hosted directory corroboration of the named hospital and Bhayli address, to be compared with the OSM Sterling Cancer Hospital point. |
| GAIL empanelled hospital directory — Sterling Cancer Hospital | public_directory_entry_reviewed | Additional independently maintained directory corroboration for the Sterling Cancer Hospital identity and Bhayli locality. |
| Gujarat Clinical Establishments registration portal — approved establishment search | official_search_interface_verified_local_extract_not_acquired | Primary state-level register to query Vadodara establishments, especially Sterling Cancer Hospital and other Bhayli clinics/hospitals. Registration number, address, type and validity can be reconciled with OSM and other registries. |
| Sterling Hospitals official Bhayli facility listing | operator_published_address_and_listing_reviewed | First-party operator cross-check of the named Bhayli site and address against NABH and HWBF documentary records. It supports facility identity/address but does not geocode the OSM node. |
| Bhayli Primary Health Centre — secondary transcription of ABDM HFR and legacy MoHFW directory | secondary_lead_not_verified_against_primary_registry | Search key and address lead for a direct primary-registry retrieval and reconciliation with the generic OSM Primary Health Centre node 7866013236. Do not treat this secondary transcription as a verified registry extract. |

## Limitations

- No independent official road, facility, or boundary geometry was downloaded and spatially matched in this audit.
- The DGHS and Vadodara district directories are potential facility cross-checks, not verified complete inventories or capacity data.
- BBS 2022 and Census India 2011 are administrative population benchmarks; no compatible administrative crosswalk to the project-defined circles has been built.
- Savar has no Sentinel-1 acquisition on the 6 October 2023 reported date; the two catalogue pairs are candidates only and no imagery has been classified.
- Bhayli TP-3/TP-4 evidence is recurring area-level media context with no discrete event date, exact flooded road, depth, duration, or surveyed extent.
- The 31 July 2019 heavy-rain date is mentioned in a separate Vadodara report; its explicit road-cutoff example is Undera and must not be transferred to Bhayli.
- NRSC cumulative flood maps and regional hazard layers are not event-specific proof of local road inundation.
- WorldPop and OSM remain model inputs, not independent validation datasets.
