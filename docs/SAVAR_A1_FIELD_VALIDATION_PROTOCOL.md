# Savar A1 field-validation protocol

**Purpose:** Collect independent observations for the 6 October 2023 reported waterlogging corridor and for current drainage/road-network validation.  
**Study boundary:** The project-defined Savar circle is an analytical boundary, not an official administrative boundary. Record the actual observation coordinates and never force an observation into the circle if it lies outside.  
**Status:** Protocol and blank templates only. No field observations are claimed.

## 1. Evidence classes

Every record must have one primary evidence class:

| Class | Meaning | Example |
|---|---|---|
| field_observed | Direct observation by the project team | GPS-located drain, road passability observed at a recorded time |
| agency_record | Data supplied by a responsible agency | As-built culvert drawing, official road inventory |
| satellite_classified | Interpreted imagery with scene ID and method | Sentinel-1 water classification after QA |
| media_reported | Published report, not independently surveyed | 6 October 2023 report of drain overflow and N5 traffic disruption |
| osm_mapped | OpenStreetMap feature/tag only | waterway=drain, culvert=yes |
| model_derived | Algorithm output | D8 flow accumulation, WorldPop weighted network distance |
| proposed_plan | Proposed or planned asset | DWASA 2016 proposed structural works |

Never promote an OSM object, model output, media report or proposed asset to field_observed or agency_record without independent evidence.

## 2. A1 survey targets

Use the following as separate survey strata, not as pre-confirmed flood points:

1. N5 / Dhaka–Aricha Highway around the Mushroom Development Institute and Savar bus-stand landmark described in the 6 October 2023 report.
2. Tongi–Ashulia–EPZ Road locations described in the same report. Keep this corridor separate from the N5 observation.
3. Every OSM drainage candidate returned by the new 2 km buffered extraction.
4. Road/waterway intersections and nearby candidate culverts, inlets and outfalls.
5. Healthcare facility access points used by the population-weighted network model.

Record exact coordinates for each observation. Do not invent coordinates from a place name or infer a flood polygon from a media article.

## 3. Drainage asset survey

Use data/templates/drainage_asset_register_template.csv. Assign a stable project asset ID, for example SAV-DRA-0001. Keep the original OSM ID or agency asset ID in a separate source field.

For every asset, record:

- Asset class: open drain, ditch, culvert, pipe, inlet, outfall, khal/channel, pump, sluice gate, retention area or other.
- Geometry and GPS accuracy; distinguish point, line and polygon observations.
- Source and evidence class: OSM tag, agency drawing, direct field observation or other.
- Upstream/downstream asset IDs only when the physical connection is observed or supported by a drawing.
- Material and cross-section shape; width, height/diameter and length where safely measurable.
- Invert elevations only where a valid survey method and vertical datum are available.
- Cover/road level, direction of flow and receiving waterbody where verified.
- Condition, sediment depth and blockage percentage. If these cannot be measured, use unknown rather than a guess.
- Pump/gate capacity and operating rules only from a manufacturer/agency record or verified operational test.
- Last inspection/maintenance date only when supported by a source.
- Photograph IDs and a brief view direction/description.

Do not open manholes, enter culverts, enter confined spaces, walk through floodwater or attempt to measure flow/capacity by unsafe methods.

## 4. Road and access observation

For each sampled road segment, record:

- Road/OSM/agency ID, coordinates of both ends and observation time.
- Road type, surface, carriageway, approximate width and visible low points.
- Waterlogging status and measured depth only when measured from a safe, dry position against the road surface.
- Passability category at the recorded time: open to all traffic, light vehicles only, heavy vehicles only, closed, or unknown.
- Vehicle class and direction affected; record each carriageway separately where needed.
- Start/end time of a closure only if observed or supported by an authoritative record.
- Alternative route only after checking it on the mapped network and, ideally, in the field.
- Photos showing the road, nearby drain/outfall and a recognizable landmark, without exposing faces or vehicle registration plates.

A road being near a drain or terrain flow path is not proof that it floods. A route becoming longer in a graph is not proof that people were unable to travel.

## 5. Flood incident record

Use data/templates/flood_incident_template.csv. Each incident record must contain:

- A unique incident ID and event ID.
- Evidence class and source ID/URL.
- Local event start/end timestamps in Asia/Dhaka, including uncertainty.
- Location name, road name, GPS coordinates, CRS and estimated horizontal accuracy.
- Water depth, minimum/maximum range, measurement method and reference surface, if directly measured.
- Road passability and affected vehicle class at the exact observation time.
- Drain overflow only if directly observed or explicitly attributed by a source.
- Rainfall and river-stage values only with source ID, time window, station/grid identity, units and vertical datum.
- Photo/video IDs, survey date and verification status.

A media-reported depth is not a field measurement. Do not copy the reported knee-deep description from Tongi–Ashulia–EPZ Road to the N5 location.

## 6. Location and measurement rules

- Store original GPS coordinates in WGS84 (EPSG:4326); store projected analysis geometry in the appropriate local UTM CRS (Savar: EPSG:32646).
- Record the device's reported horizontal accuracy in metres. If unavailable, mark it unknown.
- Record local time with explicit UTC offset, for example 2023-10-06T10:30:00+06:00.
- Elevations and invert levels require a named vertical datum and benchmark. A phone GPS altitude is not an acceptable invert survey.
- Store measurements in SI units. Preserve raw values and any later conversion.
- Do not round coordinates before saving the source record.

## 7. Confidence and verification

Use the following controlled values:

- verification_status: verified, provisional, unverified, contradicted.
- confidence: high, medium, low, unknown.

Suggested use:
- High: direct survey with coordinates, time, measurement method and supporting photos, or an authenticated agency as-built record.
- Medium: traceable agency/secondary source with clear date and location but no independent field check.
- Low: descriptive media report or OSM tag with uncertain completeness/location.
- Unknown: insufficient evidence to assign a confidence class.

Every change from unverified to verified must identify the person/role, date, method and evidence IDs. Keep contradictory observations; do not silently overwrite them.

## 8. Sampling and quality assurance

A practical first A1 round:

- Inspect all accessible drainage candidates returned by the 2 km extraction.
- Sample at least 10 road segments, stratified across N5, local roads, and roads near mapped waterways.
- Verify at least 5 healthcare facility access points and record the actual entrance/access road, not just the OSM polygon centroid.
- Attempt both reported 2023 corridors separately, but label present-day observations as current conditions, not retrospective 2023 measurements.
- Have a second team member review every asset with measured dimensions, invert elevation or blockage percentage.

Before adding records to the repository:

1. Check required IDs, dates, units, CRS and evidence class.
2. Check for duplicate IDs and duplicate coordinates.
3. Confirm every photo/video ID resolves to a file and remove personal/vehicle identifiers.
4. Check that the observation is inside/outside the project boundary correctly recorded.
5. Keep raw field sheets/photos immutable; store cleaned tables as derived outputs with a script and checksum.
6. Preserve unknown and not-applicable values distinctly; never replace missing values with zero.

## 9. Safety and permissions

- Obtain landowner/agency permission before entering restricted sites or inspecting infrastructure.
- Work in pairs and use high-visibility clothing when near roads.
- Do not stand in live traffic, enter floodwater, open covers, enter culverts or confined spaces, touch electrical/pump equipment, or approach fast-flowing water.
- Stop work during heavy rain, lightning, rising water or unsafe traffic conditions.
- Do not collect names, phone numbers, faces, vehicle registration plates or other personal identifiers.
- This protocol is not a substitute for an agency safety plan or qualified engineering survey.

## 10. Acceptance criteria

The A1 field-validation gap is not closed until the repository contains:

- Dated and georeferenced records with source/evidence classes.
- A verified sample of mapped drains/culverts and road crossings.
- At least one independent road-passability observation on each reported corridor, with current observations distinguished from historical claims.
- Verified healthcare entrance/access-road points for the facilities used in the network analysis.
- Measurement uncertainty, photo references and a reproducible QA report.
- Explicit unresolved items where permission, access or reliable measurements were unavailable.
