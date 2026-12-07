# LGED GIS / RSDMS data request — Savar A1

**Purpose:** Replace incomplete OSM road and hydrography context with authoritative or agency-maintained spatial data where LGED holds it.  
**Study area:** R-ACCESS Savar candidate circle (project-defined, approximately 14 km²); request a surrounding 2 km buffer so external network links and receiving channels are not clipped away.

## Public systems identified

- LGED GIS public map: https://gis.lged.gov.bd/Map/Public/published-map
  - The public map exposes Savar Upazila selection and layers including LGED roads, national roads, railway, embankment, water bodies, health centres, community clinics, small rivers/khal, wide rivers, settlements and administrative boundaries.
  - Its road inventory panel exposes road ID/name, upazila, road type, district, paved/unpaved length, construction year, last maintenance year, AADT and IRI. The user guide describes exporting a selected road inventory report to Excel.
- LGED Road and Structure Database Management System: https://rsdms.lged.gov.bd/home/landingpage
  - The system description identifies georeferenced rural roads, road condition, IRI, AADT, construction/maintenance history, bridges, culverts and socio-economic infrastructure.
- LGED GIS Section contact page: https://oldweb.lged.gov.bd/UnitResources.aspx?UnitID=5
  - Public page lists the GIS Section and contact details. The GIS portal home page lists gis@lged.gov.bd for queries.

## Requested spatial layers

Please provide a study-area extract (preferably GeoPackage; GeoJSON or shapefile also acceptable) for Savar Upazila covering the project boundary plus a 2 km buffer:

1. LGED road network and road centreline IDs, including road type/class, name/code, length, surface/pavement, construction year, last maintenance year, condition, IRI, AADT and any available CVD/traffic attributes.
2. Bridges and culverts: asset ID, road ID, geometry/coordinates, structure type, span/width, length, condition, inspection date, ownership and operational status.
3. Small rivers, khals, canals and other mapped natural drainage channels, including feature IDs, names, geometry, status and survey/update date.
4. Water bodies, wetlands, retention areas and embankments, with feature IDs and dates.
5. Health centres and community clinics, with facility ID, type, name, geometry, operator and operational status.
6. Administrative boundaries and relevant road/structure project boundaries.

## Required metadata and reuse terms

For each layer please include:

- Source department, dataset title, version, date of capture/update and spatial coverage.
- CRS/EPSG code, coordinate units, geometry type and field dictionary.
- Feature counts, known omissions and positional accuracy/scale.
- Whether geometry is surveyed, digitised from imagery, derived or schematic.
- Whether roads and structures are currently maintained/operational or merely proposed.
- Licence, attribution, redistribution and research-competition reuse terms.
- Any known differences between the GIS portal, RSDMS and field records.

## Specific verification questions

- Does the public map's "Small River or Khal" layer represent surveyed channels, digitised map features or a generalized reference layer?
- Are tertiary/secondary roadside drains, box culverts, pipe crossings, inlets, outfalls and pump stations recorded in any LGED or partner database?
- Can the road/structure export include geometry, not only an Excel summary?
- Which department currently owns and maintains stormwater assets within Savar Paurashava and the surrounding areas?
- Can the agency provide a dated asset-status field distinguishing existing, under construction, proposed, abandoned and transferred assets?

## Suggested email

Subject: Research GIS data request — Savar roads, bridges, culverts and hydrography

Dear LGED GIS Section,

We are undertaking a research project on flood-related transport resilience in Savar. We would like to request a geospatial extract for the project-defined Savar study area and a 2 km surrounding buffer.

The most important layers are the LGED road network, bridge/culvert inventory, small rivers/khal, waterbodies, embankments and health/community-clinic facilities. Road attributes such as road type, surface, condition, IRI, AADT, construction year and last maintenance year would be particularly valuable.

Please advise whether these data can be supplied as a GeoPackage, GeoJSON or shapefile, with source dates, CRS, field definitions, positional accuracy and reuse/attribution conditions. We would also appreciate confirmation of whether mapped structures are surveyed and whether each asset is existing/operational or only proposed.

We will keep agency-maintained context separate from OSM and will not treat proposed works as existing assets.

Thank you for your guidance.

Sincerely,

[Research team / institution]  
[Contact email]
