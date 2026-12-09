# R-ACCESS field-survey protocol

**Version:** 1.0 · **Prepared:** 2026-12-07  
**Applies to:** Savar, Bangladesh and Bhayli, Vadodara, India  
**Purpose:** convert terrain/road screening candidates into verified infrastructure and event evidence without confusing proxies with surveyed assets.

## 1. Safety and authority

- Do not enter a drain, culvert, river, flooded road, confined space or unstable embankment.
- Do not conduct measurements in active floodwater or live traffic lanes. Obtain road-authority permission and use a traffic-management plan.
- Use trained personnel, PPE, high-visibility clothing, safe roadside positioning and a buddy system.
- Do not lift manhole covers or enter utility chambers without the responsible authority and confined-space procedures.
- A student/research survey records evidence; it does not certify structural safety, hydraulic capacity or permission to close a road.
- Do not publish identifiable residents, vehicle plates, phone numbers or sensitive property information in public evidence.

## 2. Evidence classes

Every record must use one of these source/evidence labels:

| Label | Meaning | Permitted interpretation |
|---|---|---|
| official_gis | Data supplied by a responsible authority | Official mapped context; confirm currency and scale |
| as_built_document | Construction drawing or completion record | Design/as-built geometry; verify whether it matches current field condition |
| field_surveyed | Direct measurement by a named method and date | Survey observation within stated accuracy and safety limits |
| remote_sensing | Dated satellite/aerial interpretation | Image-derived observation with sensor, resolution and interpretation caveats |
| media_reported | News or public report | Reported event/location, not automatically exact GPS or measured depth |
| osm_context | OpenStreetMap feature | Mapped context; not an authoritative asset register |
| terrain_proxy | DEM-derived slope/flow/relative-elevation indicator | Screening only; not a physical drain or observed watercourse |
| inferred | Analyst interpretation | Must state inputs, method and uncertainty; never label as observed |

## 3. Drainage asset survey

Use data/templates/drainage_asset_register_template.csv. Assign a stable ID to every observed asset. Record asset type (open drain, covered drain, pipe, culvert, bridge opening, khal/kaan, pond, outfall, pump, gate or inlet), managing authority, coordinates, survey method, date and photos.

For each accessible asset, record:
- Upstream/downstream connection and receiving waterbody, if physically verified.
- Cross-section shape and dimensions; pipe diameter where applicable.
- Upstream/downstream invert levels and the vertical datum used.
- Cover/road level where relevant.
- Material, visible condition, sediment depth and blockage estimate.
- Pump/gate type and operating rule only when confirmed from a responsible operator or document.
- Source document, URL, checksum and confidence.

Do not estimate hidden pipe dimensions from a surface opening. Do not assume a pipe's invert is at ground level. If a measurement is unavailable or unsafe, leave it blank and explain why.

## 4. Road low points and crossing survey

Use data/templates/road_crossing_survey_template.csv. Prioritise locations where independent evidence converges:
- road/flow screening overlap;
- road close to a mapped watercourse;
- a dated waterlogging report;
- a mapped bridge, culvert, ford or low point;
- high consequence for access to a hospital, fire station or other essential service.

Record the road segment identifier, exact point role, road crown/edge levels, adjacent low point, crossing dimensions, water marks and observed passability. Keep the OSM way ID as a cross-reference, not as a permanent asset ID. Survey elevations only with a named method and vertical datum.

## 5. Flood / waterlogging incident observation

Use data/templates/flood_incident_observation_template.csv. A useful event record needs:
- event date and start/end time, including time zone;
- exact location and location method/accuracy;
- road link or crossing affected;
- water depth and measurement method, if measured;
- extent geometry or photographs with viewing direction;
- closure/opening status and timestamps, if confirmed;
- rainfall and water-level station references, including temporal window;
- source URL/document, publication date, file checksum and evidence class.

A news story that names a road but gives no GPS or depth must be recorded as media_reported; use a landmark proxy only with an explicit offset/method. Do not create a polygon from a point or claim an event time that the source does not provide.

## 6. Coordinate and level quality control

- Store coordinates as longitude/latitude in EPSG:4326 for interchange; record the source CRS and transform used.
- Keep elevation observations in metres and always name the vertical datum. Do not mix local benchmarks, PWD, MSL or other datums without a documented transformation.
- Record horizontal/vertical accuracy, equipment, calibration and operator.
- Photograph benchmark/control points where permitted.
- Check geometry validity, duplicates, coordinate outliers and impossible dimensions before publishing.
- A GPS phone coordinate is suitable for approximate asset location, not centimetre-level invert or road-level survey.

## 7. Prioritisation and minimum field pack

For each candidate site, prepare:
1. candidate ID and map extract;
2. nearby road and facility references;
3. terrain-screening result and its sensitivity;
4. known reported events and their source quality;
5. nearby mapped watercourses and the explicit warning that OSM coverage may be incomplete;
6. survey checklist and safety/permission notes.

A candidate is upgraded from screening_only to field_verified only after the physical feature has been visited or measured and the evidence is stored. A terrain corridor alone never qualifies.

## 8. Data handling and review

- Preserve original photos and source documents in a controlled raw-data location; do not overwrite them.
- Create derivative, redacted public images separately where needed.
- Record SHA-256 for each source file and each published survey export.
- Review every record for completeness, evidence class, coordinate plausibility and vertical datum.
- Require a second reviewer for invert levels, crossing dimensions and any claim used to justify an engineering intervention.
- Retain unresolved conflicts as separate records with notes; do not average conflicting measurements without a method.

## 9. Survey exit criteria

A candidate crossing is ready for a preliminary engineering review only when the physical crossing, road low point, upstream/downstream drainage connection, dimensions, levels, condition and evidence provenance are documented. Hydraulic capacity or design intervention still requires qualified engineering analysis, design rainfall, boundary conditions and applicable local standards.


## 10. Vertical control point registry and acceptance

Use `data/templates/vertical_control_points_template.csv` for each authoritative or project control point. Validate the registry with:

```bash
python scripts/validate_vertical_control.py \
  --input data/field/vertical_control_points.csv \
  --output reports/vertical_control_audit.json \
  --strict
```

A control point cannot be marked verified without a named vertical datum, benchmark authority/identifier, stated horizontal and vertical accuracy, survey method, equipment and calibration reference, UTC observation time, traceable source evidence, checksum, and independent reviewer. A provisional point is not accepted as vertical control.

Every absolute drainage invert, culvert level, road crown/edge level or water-surface elevation must carry the relevant control-point ID and vertical datum. A relative water-depth measurement may use a named reference surface (such as the road surface) with its method and measurement accuracy; do not treat that relative depth as an absolute elevation without verified vertical control. If an absolute level's datum or benchmark tie is unknown, retain it as unreferenced and do not combine it with other elevations.

The validator does not perform datum conversion, geoid correction or engineering certification. Any conversion between PWD, MSL, local project benchmarks or another datum requires a documented, independently checked transformation and must preserve the original source elevation.

Check survey records against the verified control registry using `scripts/validate_survey_control_links.py`. Absolute elevations require a verified control point in the same study area and an exact datum-label match. The link validator performs no conversion.

Record any proposed datum conversion separately using `data/templates/vertical_datum_transformations_template.csv`. Savar and Bhayli control networks must remain separate unless an authoritative common datum and independently reviewed transformation are documented.
