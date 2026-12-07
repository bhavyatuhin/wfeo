# Bhayli P1 field-validation protocol

**Project:** R-ACCESS — WFEO 2027 Challenge 4  
**Priority:** P1 engineering investigation — Bhayli, Vadodara, Gujarat, India  
**Prepared:** 2026-12-08  
**Status:** Desktop screening protocol; no field survey is claimed.

## 1. Why these three sites remain first

The three P1 locations were selected from terrain/road-overlap persistence screening. Their priority means **investigate first**, not "highest proven flood risk". The four-scenario catchment audit shows substantial dependence on depression-conditioning assumptions. A second, reproducible local diagnostic was added in `scripts/audit_bhayli_p1_outlet_sensitivity.py` and its outputs are written to `data/processed/bhayli/engineering/p1_outlet_sensitivity_audit_v1/`.

| Candidate | Mapped OSM road | Candidate coordinate (lon, lat) | Snapped raster outlet (lon, lat) | Candidate-to-outlet snap |
|---|---|---:|---:|---:|
| BHY-30M-C29FA48608 | way:918117103 | 73.1335542, 22.2873274 | 73.1334103, 22.2872018 | 20.33 m |
| BHY-30M-C6941365ED | way:371443349 | 73.1216593, 22.2866798 | 73.1217710, 22.2867965 | 17.31 m |
| BHY-30M-37070D13C7 | way:927080317 | 73.1201983, 22.2880372 | 73.1202975, 22.2881341 | 14.82 m |

The snapped outlet is a 30 m raster cell chosen from a persistent mapped road/flow-overlap screen. It is **not** a surveyed drain, culvert, bridge, ditch or road low point. The coordinates are navigation aids for inspection, not set-out coordinates.

## 2. What the latest diagnostic establishes

The diagnostic compares four existing D8 flow-direction, contributing-area, fill-depth and conditioned-DEM scenarios in a roughly 1 km by 1 km local square (500 m half-width) around each snapped outlet. It also measures proximity from the representative candidate point to the currently mapped OSM waterway and waterbody context layers.

| Candidate | D8 direction code at outlet stable across all four scenarios? | Fraction of valid local cells with identical D8 code in all four scenarios | Nearest mapped waterway | Nearest mapped waterbody |
|---|---:|---:|---:|---:|
| C29FA48608 | No | 72.9% | 2,162 m | 791 m |
| C6941365ED | No | 54.7% | 2,766 m | 449 m |
| 37070D13C7 | Yes | 56.0% | 2,978 m | 660 m |

Interpretation:

- C29FA48608 has the strongest local direction-code agreement of these three windows, but its outlet direction still changes between conditioning scenarios.
- C6941365ED has the weakest local direction-code agreement and an unstable outlet direction. Its contributing area changes from approximately 0.63 ha (0.5 m fill) to 6,239.6 ha (unlimited fill).
- 37070D13C7 has a stable direction code at the single outlet cell, but only 56.0% of valid cells in the local window have identical direction codes across all four scenarios. Its contributing area changes from approximately 1.53 ha to 6,237.1 ha.
- The closest mapped OSM waterway line is more than 2.1 km from each candidate, while mapped waterbody features are 449–791 m away. The waterway context layer contains only one feature. This is evidence of **sparse mapped hydrography around these sites**, not evidence that no physical drains or channels exist.
- C6941365ED and 37070D13C7 have near-identical catchment footprints under the 1 m, 2 m and unlimited-fill scenarios, but are disjoint in the 0.5 m scenario. Do not double-count their larger scenario catchments as independent watersheds.

D8 code agreement is a model-stability diagnostic, not validation of real flow direction. The local window is a square diagnostic footprint, not a hydrologic catchment. The DEM is a 30 m surface model and cannot resolve road crowns, kerbs, roadside drains, culvert barrels or small embankments.

## 3. Required field observations — each site separately

Visit all three sites; do not assume that nearby sites share a drainage structure. At each location:

1. **Confirm the road location and identity**
   - Record GNSS point at the actual low point / crossing and a second point at each end of the relevant road segment.
   - Record horizontal accuracy, coordinate reference system, date/time, road name, OSM way ID and whether the mapped geometry matches the road on the ground.
   - Photograph both road approaches, road surface, shoulders, side drains and any visible water path.

2. **Trace the actual drainage path**
   - Walk upstream and downstream far enough to identify the contributing ditch/channel, any split or junction, the crossing structure, and the receiving outfall.
   - Record whether the feature is a roadside drain, natural channel, pipe culvert, box culvert, bridge opening, ford, overland low point, or no visible connection.
   - Record upstream/downstream asset links and flow direction. Do not infer connectivity from proximity alone.

3. **Survey levels using one documented vertical datum**
   - Survey road crown, both road edges, channel bed, drain invert, culvert inlet/outlet invert, headwall, outfall and downstream control level.
   - Record benchmark ID, datum, instrument, closure/error check, units and vertical uncertainty.
   - Take at least one cross-section upstream, one through the road crossing, and one downstream; add sections at abrupt changes or junctions.
   - A phone GNSS elevation is not an acceptable substitute for a level survey of invert/crown elevations.

4. **Measure structure geometry and condition**
   - Count barrels/openings; record material, shape, span/diameter, rise, length, inlet/outlet orientation and visible damage.
   - Estimate or measure sediment depth and blockage only with a stated method; record debris, vegetation, erosion, scour, collapse, illegal connections and maintenance evidence.
   - Record pump, gate or flap-gate presence and observed operating status without assuming that a static visit establishes normal operation.

5. **Record waterlogging evidence**
   - Record date/time, recent rainfall source and accumulation period, water depth with measurement method, extent polygon/line, duration if known, road passability, vehicle class affected and closure/reopening times.
   - Distinguish direct observation, dated photo, authority log, interview, media report and inferred evidence.
   - Obtain consent before collecting identifiable people or private-property information.

## 4. Site-specific inspection emphasis

| Candidate | Why inspect | First questions on site |
|---|---|---|
| C29FA48608 / way:918117103 | Its catchment estimates are smaller than the other two but still vary from 11.16 to 179.82 ha; the outlet direction is conditioning-sensitive | Is the snapped cell actually at a road low point or crossing? Is there a continuous visible channel/ditch approaching it? What feature controls the flow path? |
| C6941365ED / way:371443349 | Most unstable of the three: local direction agreement 54.7%, outlet direction changes, and catchment area ranges from 0.63 to 6,239.6 ha | Is there a road embankment, filled depression, blocked or buried channel, or artificial diversion that the 30 m DEM cannot represent? Are C694 and C370 physically connected upstream or separated by a road/drain structure? |
| 37070D13C7 / way:927080317 | Outlet code is stable, but only 56.0% of local direction codes agree and basin size remains extremely conditioning-sensitive | Does the road intersect a real drain/channel, or is the raster overlap an artefact of road/terrain representation? Is this site part of the same physical drainage system as C694? |

## 5. Minimum evidence to promote a candidate

A candidate must not be promoted from "terrain screening" to "confirmed drainage crossing" until the record contains:

- Field-confirmed coordinates and road identity.
- A photographed and described physical drainage feature or a documented finding that none is visible.
- Surveyed cross-sections and invert/road levels tied to a stated vertical datum, where a structure exists.
- Upstream/downstream connectivity and receiving outfall.
- Condition/blockage observations with method and timestamp.
- Independent review of survey completeness and coordinate/level quality.

A candidate can be closed as a false positive only with a recorded inspection finding and photographs; absence from OSM is not sufficient.

## 6. Existing templates and recording

Use:

- `data/templates/drainage_asset_register_template.csv` for each confirmed asset.
- `data/templates/flood_incident_observation_template.csv` for dated waterlogging events.
- `data/processed/bhayli/engineering/field_investigation_register_v1/` as the current screening register; do not overwrite its original evidence.

Create a unique `asset_id` for each physical drain/crossing and a unique `event_id` for each observed event. Link photos and survey sheets by stable IDs. Preserve raw field notes and original photographs; derived values belong in a separate processed output with a manifest.

## 7. Decision gate before runoff or hydraulic calculations

Do **not** calculate site design discharge from these terrain-derived areas yet. A defensible next-stage calculation needs, at minimum:

- A physically verified contributing drainage boundary or surveyed drain network.
- Applicable rainfall intensity-duration data for the required design standard and time of concentration.
- Land cover / runoff parameters with justified values and uncertainty.
- A documented method for losses, routing and any storage.
- Downstream/outfall water-level boundary conditions.
- Structure geometry and condition, plus calibration/validation observations where a hydraulic model is proposed.

The IIT Madras IDF capture is a regional gridded estimate approximately 3.8 km from the Bhayli project centre, not a site gauge or sub-hourly local IDF. Do not combine it with unstable catchment polygons to produce a precise peak discharge.

## 8. Additional road-connectivity verification sites

The corrected 2 km buffered OSM driving graph has 40 weakly connected components; only one contains mapped healthcare nodes. The population-weighted analysis assigns approximately 280 modelled people to two small residential components with no route to a mapped healthcare feature. This is an OSM graph gap, not proof of real-world isolation.

| OSM way | Mapped class | Modelled population weight | Component | Straight-line gap to healthcare-connected road component | Approximate location |
|---|---|---:|---:|---:|---|
| 1305401271 | residential | 217.14 | 5 nodes, 8 directed edges | 214.11 m | 73.1308° E, 22.2874° N |
| 929704232 | residential | 62.98 | 2 nodes, 2 directed edges | 1,112.02 m | 73.1194° E, 22.2892° N |

At each segment, verify whether it is a public residential road, private driveway, gated access, pedestrian lane, disconnected cul-de-sac, or incomplete OSM mapping. Record the physical connection to the wider road network, road width, surface, access restrictions and photographs. Do not create a synthetic connector in the graph simply because a nearby route seems plausible.

The 100 m WorldPop raster also identifies approximately 2,397 modelled people in cells more than 100 m from the nearest mapped driving-road node and about 60 in cells more than 250 m away. These are population-grid-to-road snapping distances, not measured household access distances. Use them as a secondary inspection queue after verifying the two isolated components.

The corrected road input is `data/processed/bhayli/transport_network/bhayli_roads_buffer_2km.geojson`; source node points are `data/processed/bhayli/transport_network/bhayli_road_nodes_buffer_2km.geojson`. The 2 km buffer is not a complete citywide network. The 88 mapped healthcare/emergency features are OSM objects, not an official or verified facility register.

## 9. Additional municipal design-document lead — not yet linked to P1

A public mirror of VMC tender 590/2026-27 contains drawings for **Bhayali TP 04, Final Plot 157**. Its separate storm-water layout drawing states:

- One 300 mm diameter RCC NP2 stormwater pipe, 245.47 running metres.
- Twelve catch pits.
- One percolation well.

These quantities are transcribed into `data/processed/bhayli/engineering/documentary_drainage_design_evidence_v1.csv` with a documentary-only evidence class. The tender document identifies VMC as client and Dhaval Engineers as consultant. The stormwater drawing title block is undated, says purpose **REVIEW**, gives scale NTS, and does not provide georeferenced coordinates. Construction/completion is not verified.

The official VUDA register lists Bhayli TP Scheme 4 as a final scheme, but the available public map page does not locate FP 157 in the coordinate system of this project. Therefore:

- Do not add these assets to the P1 candidate map.
- Do not infer that this development's drainage connects to any of the three P1 outlets.
- Do not use the design quantities as as-built inventory, capacity or evidence of hydraulic adequacy.
- Request the approved, georeferenced layout and as-built survey from VMC; verify the parcel location against the P1 candidates and the project boundary before spatial integration.
- The drawing is marked as the consultant's property. Obtain permission and an authoritative copy before reproducing its geometry.

Sources: [VMC tender record 590/2026-27](https://tenders.infralens.in/tender/590-2026-27-366110), [drawing PDF](https://tenders.infralens.in/dl/2026_VMCVadodar_366110_1/001_DWGs_BHAYALI_TP_4_FP_157.pdf), [official VUDA TP scheme register](https://www.vuda.co.in/tpscheme.htm).

## 10. Reproducibility

- Script: `scripts/audit_bhayli_p1_outlet_sensitivity.py`
- Workflow: `.github/workflows/bhayli-p1-outlet-sensitivity.yml`
- Outputs: `data/processed/bhayli/engineering/p1_outlet_sensitivity_audit_v1/`
- The workflow hydrates only the required LFS rasters, verifies that the working files are not pointer stubs, runs the diagnostic, validates the three-feature GeoJSON, uploads an artifact and commits the outputs.

This protocol is an investigation plan, not a claim that fieldwork has been completed.
