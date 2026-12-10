# R-ACCESS: Resilient Access Continuity and Early-warning Support System

**WFEO 2027 Hackathon — Challenge 4: Resilient Urban and Territorial Transport Systems**  
**Submission draft · 10 December 2026 · English**

## 1. Problem

Water-related transport disruption can turn a local road failure into an access problem: a short closure may force longer journeys to healthcare and other essential services, while communities and local operators may lack timely, location-specific information about changing conditions. A map of potential exposure is not enough. A useful resilience system must connect risk knowledge, monitoring, human verification, communication and a practical response.

Our project studies two independent candidate areas: Bhayli, Vadodara (India) and Savar (Bangladesh). Savar has a media-reported N5 waterlogging event, a first road-network stress test and an official river-gauge station metadata record. Bhayli has terrain/hydrology screening, a mapped-ford stress test and recent area-level waterlogging reports. The evidence types and scenario assumptions differ; we do not merge the two areas or present them as equally validated.

## 2. Proposed solution

**R-ACCESS** is a low-cost, human-supervised transport-continuity system. It combines:

1. GIS screening to identify road pinch points and nearby essential facilities for further inspection.
2. A proposed roadside water-level node using a waterproof non-contact sensor, microcontroller, power supply and locally compliant communications.
3. A dashboard that checks timestamp, data freshness and reading quality, then raises configurable advisory states.
4. A human verification step before an authorised road operator records a closure or reopening.
5. A road-network scenario engine that assesses alternate access to essential facilities when a link is confirmed or hypothetically closed.
6. An event and recovery log that supports inspection, maintenance and learning after an incident.

The central engineering principle is that a sensor alert is not a road closure. The system supports accountable people; it does not replace road authorities or emergency services.

## 3. Resilience logic

The design is organised around the four resilience dimensions highlighted in Challenge 4:

- **Robustness:** repeated-sample filtering, data-quality checks, a surveyed reference datum and human verification reduce dependence on a single noisy sensor value.
- **Redundancy:** the road-network analysis identifies alternate access paths; the communications design includes store-and-forward and manual reporting fallbacks.
- **Resourcefulness:** modular components, local maintenance roles and a staged one-site pilot are intended to support repair and adaptation with locally available resources.
- **Rapidity:** timestamped ingestion, explicit alert states, route-impact analysis and an auditable reopening process are designed to shorten the path from detection to coordinated response.

These are design contributions, not measured performance results. No alert-latency, uptime or recovery-time target is claimed as achieved.

## 4. Technical design

A remote node measures distance from a fixed sensor to the water surface. After a surveyed reference elevation is established, water level can be estimated from the sensor-to-water distance. The node transmits timestamped readings to a gateway. The ingestion layer checks node identity, valid range, timestamps, repeated samples and heartbeat status.

The alert state machine distinguishes Normal, Watch, Warning, Verification Pending, Confirmed Closure, Reopening Pending and Unknown. Prototype logic uses repeated readings and hysteresis to avoid reacting to a single noisy sample. Thresholds must be configured for each site using a surveyed road datum, safe-passage criteria and approval from the responsible authority. Stale or missing data is shown as Unknown, never as safe.

Once an authorised operator confirms a closure, the network module removes the affected road link from the routing graph and recalculates access to essential facilities. It reports destinations that remain reachable, those that become unreachable and route changes where the network data supports them. Any suggested route remains subject to local verification.

## 5. Evidence and worked cases

### Savar, Bangladesh

Dhaka Tribune reported that on 6 October 2023 waterlogging disrupted vehicle movement in front of the Mushroom Development Institute near Savar bus stand on the Dhaka–Aricha Highway (N5). We geocoded the named landmark using its mapped OpenStreetMap location. The nearest mapped N5 road-edge segment in the project road inventory is about 57.24 m from the landmark; the segment's nearest endpoint is about 59.88 m away. This is a landmark-based location proxy, not event GPS: the article gives no exact flood coordinate, depth, duration or polygon. The same report separately describes knee-deep water on the Baipail–Jamgora–Narsinghpur corridor. Those anchors are about 10.24 km and 10.54 km from the Savar circle centre, outside our 2.111 km-radius candidate area; their reported depth is not attributed to the N5 event. The Savar Municipality Climate Action Plan identifies heavy rainfall/waterlogging as a municipal hazard and reports its own overall ward exposure indices highest in Wards 6 and 9 (13.15 and 13.04). These are municipal-plan indices, not R-ACCESS scores and have not been joined to our candidate circle.

The official BWDB water-level availability report lists tidal Dhaleswari gauge SW69 (Savar) at 23.8403 N, 90.2439 E, about 1.55 km from our project centre and inside the project-defined study circle. The report lists water-level records from 1 April 1945 through 30 September 2026. We have georeferenced the station metadata and added it to the Savar map as river-stage context. The actual time series has not yet been acquired or quality-controlled. Because the gauge is tidal and measures river stage, it is not a local roadside-drain or street-water sensor.

A reproducible OSM network stress test uses the reported-event landmark's nearest endpoint on the matched N5 segment. The road graph contains 5,537 nodes and 11,583 directed edges. We remove one 111.08 m one-way segment (OSM way 384957857) as a hypothetical full closure. From the event-side endpoint, all 95 mapped healthcare features remain reachable, while 30 routes become longer; the median detour among affected routes is 322.77 m. In the reverse direction, 93 of 95 facilities can reach the event endpoint in the baseline directed graph; two are already unreachable, and the closure causes no additional loss in that direction. This directional difference follows the mapped one-way restriction. Seven facility representative-point snaps are more than 50 m from the road graph, one is more than 100 m, and the maximum is 102.94 m. Polygon facilities use representative points rather than verified entrances. The scenario is a modelled road-edge removal, not evidence that the road was fully closed during the reported event.

### Bhayli, Vadodara, India

A 1 July 2019 report identifies recurring waterlogging in Vasna-Bhayli TP-3 and TP-4 while drainage infrastructure remained incomplete. We used RERA parcel reference points for TP-3 FP-118 and TP-4 FP-134 to narrow nearby roads: TP-3's nearest local road is an unnamed residential OSM segment about 74.7 m from the parcel anchor, while TP-4's nearest named road is Vasna–Bhayli Main Road about 133.9 m away; a mapped 5.31 m segment overlaps a conditioning-sensitive 10 ha terrain corridor. These are candidate inspection roads, not roads confirmed flooded by the article, and parcel coordinates are not flood-event GPS.

Two more recent media reports add area-level event context. A 25 July 2026 report says 24 people were evacuated from waterlogged areas in Bhayli. A 1 August 2026 report says VMC deployed pumps in Bhayli and Bil where stormwater drainage infrastructure was yet to be completed. Neither report provides an exact street coordinate, measured water depth or surveyed drain asset. We have therefore recorded both as area-level evidence and have not geocoded them to the Bhayli centre.

A separate mapped-ford stress test removes the OSM ford way from the Bhayli road graph. Ten healthcare destinations remain reachable, while shortest-route distances increase by approximately 109–275 m. This demonstrates how the system can quantify conditional access consequences. It is not evidence that the ford flooded or was closed in a real event.

Three candidate upstream D8 basins were delineated under four terrain-conditioning scenarios. Two nearby candidates produce almost coincident basins under some scenarios, but estimated areas change dramatically with depression-filling assumptions. We therefore treat these outputs as terrain-derived screening and sensitivity evidence, not validated watersheds or design catchments. A spatial cross-check found the Savar N5 road reference does not coincide with current terrain-corridor intersections; this flags a gap between coarse terrain screening and local road-drainage processes, not a contradiction of the reported event.

### Evidence boundaries and remaining gaps

A separate Bhayli OSM geometry-topology audit screened 23,302 road segments against seven mapped waterway lines in the 2 km context. It found six exact road/waterway geometry intersections and 93 additional pairs within 15 m that do not intersect. All six exact intersections remain NOT_SURVEYED; there are zero field-verified physical crossings and zero field-verified hydraulic links. None of the three P1 terrain-screening candidates has an exact mapped road/waterway intersection within the 500 m review radius; the nearest investigation records are proximity-only. These are map-topology screening results, not proof of a physical opening, hydraulic connection or absence of unmapped drains.

The mapped OSM hydrology inventory in Savar contains only seven line features and is explicitly incomplete, so unrecorded roadside drains remain possible. We do not yet have authoritative, complete stormwater-drain and culvert geometry, invert levels, surveyed road low points, local water-depth observations or a calibrated hydraulic model for either study area. VMC's municipal rainfall sensor page is an acquisition lead, but station coordinates and export access have not been confirmed; the snapshot reviewed displayed readings dated 30 November 2026. Gujarat rainfall telemetry was rejected for design use due to quality concerns, and the regional IIT Madras IDF capture is not a site-calibrated design storm. None of these analyses predicts a future flood or establishes hydraulic capacity.

## 6. Prototype

The browser prototype now contains two deliberately separate workspaces. The Network Analysis workspace loads committed road, healthcare-facility, terrain-flow exposure and population-cell datasets for the selected study area. An operator can select screened road links and the browser removes them from the directed road graph, recalculates alternate routes and facility accessibility, and recomputes population-weighted access where the underlying population cells are available. Screened links can be found by road name, highway class, OSM way ID or endpoint-node pair. The facility impact matrix can be searched by facility name, category or OSM ID and filtered to all facilities, detoured/newly disconnected facilities, or newly disconnected facilities only. Scenario JSON and facility-impact CSV exports preserve the assumptions, limitations and facility-level results. The JSON export is schema version 4 and records the deterministic intervention ranking rule: newly disconnected facilities first, then aggregate additional network distance, then terrain-flow overlap length. This is a screening order, not a calibrated flood-risk or cost-benefit score; single-link stress results are independent and non-additive.

The Network Analysis workspace performs this arbitrary-link recomputation in the browser from committed datasets; it does not call the separate FastAPI recomputation endpoints. The Operations panel also offers explicit buttons for two fixed, versioned reference scenarios: Savar N5 and the Bhayli mapped ford. When the FastAPI service and required inputs are available, the backend independently rebuilds the directed graph and reports graph diagnostics, bidirectional facility reachability, detour counts and scenario limitations. These fixed server scenarios are operator-initiated, do not consume synthetic sensor readings and do not provide arbitrary server-side link editing. If the service or inputs are unavailable, the panel reports the failure rather than substituting an archived result. The incident-monitoring demonstration remains a separate, synthetic-only workflow: an operator can add test readings, change illustrative thresholds, observe alert states, simulate sensor outage, acknowledge an advisory and record a demonstration field-check step. Its event log is session-only and is not connected to the road-closure graph. No live sensor, persistent operational log, real road-status change, public warning or field-validated warning service is claimed.

## 7. Feasibility and affordability

A one-site pilot can use commercially available development hardware: an ESP32-class microcontroller, waterproof ultrasonic sensor, matching radio modules or an alternative locally approved communications link, solar charging, battery storage and weather-resistant enclosures. The current India retail-listing review gives a listed-price subtotal of approximately ₹5,716 for a node-and-gateway hardware set. A provisional ₹1,500–₹3,000 allowance for mounting and electrical accessories produces a planning range of approximately ₹7,216–₹8,716 before installation labour, site survey, shipping, connectivity, commissioning and maintenance. These are indicative desktop estimates, not procurement quotations or an installed system price.

Before deployment, the team must survey the site, measure node power consumption, size solar and battery storage, confirm radio regulations and coverage, establish the water-level datum, calibrate the sensor against a staff gauge, and agree operating responsibilities with the road authority. Maintenance includes sensor cleaning, enclosure and mount checks, battery/solar inspection, manual level comparisons, software updates and post-event review.

## 8. Inclusion, impact and scalability

R-ACCESS focuses on continuity of access to essential services rather than a hazard score alone. A deployment should include local-language alerts, clear location names, more than one communication channel and community feedback. People without smartphones or reliable data access must not be excluded. The road authority retains responsibility for closure and reopening decisions.

A pilot should measure sensor uptime, valid-reading fraction, alert latency, false and missed alerts, time to human verification, route availability to essential facilities, detour changes and time to inspected reopening. We do not claim lives saved, economic losses avoided or population impact until these outcomes are measured with suitable denominators and a documented observation period.

The system is modular: local authorities can start with one critical site, learn from a supervised pilot, then add nodes and road links. Savar can be a separate transferability case, but its thresholds, network assumptions and costs must be established independently.

## 9. Conclusion

R-ACCESS turns location-specific monitoring into an accountable transport response. Its contribution is the complete decision chain: identify where to inspect, observe conditions, validate the signal, assess essential-service access, communicate an approved action and document recovery. The current prototype and GIS analysis establish a reproducible proof of concept. Field calibration, authority partnership and a monitored pilot remain necessary before operational deployment.

## References

- WFEO, 2027 Challenge 4: https://worldengineeringday.net/hackathon/2027-challenge-4/
- UNDRR/WMO, Early Warnings for All: https://earlywarningsforall.org/site/early-warnings-all
- UNDRR, Words into Action: Multi-hazard early warning systems: https://www.undrr.org/words-into-action/guide-multi-hazard-early-warning
- Bangladesh LoRa flood-monitoring study (2026): https://doi.org/10.1016/j.procs.2026.06.403
- FLOODLINK (IEEE, 2026): https://doi.org/10.1109/I-SMAC70384.2026.11747927
- Government of Gujarat, Vadodara District Disaster Management Plan 2024–25: https://gsdma.org/uploads/Assets/ddmp2024/vadodara-ddmp-202406202024042349171.pdf
- Savar Municipality, Climate Action Plan (2024): https://wasteconcern.org/wp-content/uploads/2026/01/Savar-Climate-Action-Plan-Book_compressed.pdf
- Times of India, reported Bhayli/Vadodara waterlogging and stranded vehicles (25 July 2024): https://timesofindia.indiatimes.com/city/vadodara/kids-stranded-on-waterlogged-roads-due-to-heavy-rain/articleshow/111999460.cms
- Dhaka Tribune, reported Savar/Ashulia waterlogging and transport disruption (6 October 2023): https://www.dhakatribune.com/bangladesh/327241/waterlogging
- Times of India, 24 people evacuated from waterlogged areas in Bhayli (25 July 2026): https://timesofindia.indiatimes.com/city/vadodara/rain-takes-a-breather-in-vadodara/articleshow/132613921.cms
- Times of India, VMC pump deployment and incomplete stormwater infrastructure in Bhayli/Bil (1 August 2026): https://timesofindia.indiatimes.com/city/vadodara/rain-returns-emergency-response-mitigates-pain/articleshow/132776382.cms
- BWDB, Water Level Data Availability Report Summary (All River), station SW69 Savar: https://www.hydrology.bwdb.gov.bd/includes/water_level_data_available_print.php?dist=&river=#page=3
- OpenStreetMap / Mapcarta, mapped National Mushroom Development and Extension Center landmark location used only as a geocoding reference: https://mapcarta.com/N5263010121
