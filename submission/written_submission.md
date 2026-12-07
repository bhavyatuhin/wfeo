# R-ACCESS: Resilient Access Continuity and Early-warning Support System

**WFEO 2027 Hackathon — Challenge 4: Resilient Urban and Territorial Transport Systems**  
**Submission draft · 7 December 2026 · English**

## 1. Problem

Water-related transport disruption can turn a local road failure into an access problem: a short closure may force longer journeys to healthcare and other essential services, while communities and local operators may lack timely, location-specific information about changing conditions. A map of potential exposure is not enough. A useful resilience system must connect risk knowledge, monitoring, human verification, communication and a practical response.

Our project studies two independent candidate areas: Bhayli, Vadodara (India) and Savar (Bangladesh). Savar now has a geolocated, media-reported road-waterlogging event on the Dhaka–Aricha Highway (N5) near Savar bus stand. Bhayli has a stronger terrain/network engineering investigation but its reported flood evidence is currently less spatially specific. We do not merge the two areas or present their data as equally validated.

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

## 5. Evidence and worked case

Savar now has one road-specific event lead inside the project-defined study circle. Dhaka Tribune reported that on 6 October 2023 waterlogging disrupted vehicle movement in front of the Mushroom Development Institute near Savar bus stand on the Dhaka–Aricha Highway (N5). We geocoded the named landmark using its mapped OpenStreetMap location and measured the nearest N5 road centreline in our road inventory at 57.17 m. The landmark is approximately 388 m from the centre of our 14 km² candidate circle. This is a landmark-based location proxy, not event GPS: the article gives no exact flood coordinate, depth, duration or polygon. The same report separately describes knee-deep water on the Baipail–Jamgora–Narsinghpur corridor. Geocoded Baipail and Jamgora anchors are approximately 10.24 km and 10.54 km from the Savar circle centre, outside our 2.111 km-radius candidate area; this is a separate external event lead, and its depth is not attributed to N5. The Savar Municipality Climate Action Plan identifies heavy rainfall/waterlogging as a municipal hazard, with its own overall ward exposure index highest in Wards 6 and 9 (13.15 and 13.04); these are municipal-plan indices, not R-ACCESS scores and have not been joined to our candidate circle. In Bhayli, a 25 July 2024 report describes waterlogged roads and stranded vehicles in Bhayli, but does not name the specific road segment. A 1 July 2019 report more specifically identifies recurring waterlogging in Vasna-Bhayli TP-3 and TP-4 while the drainage network remained incomplete. We used RERA parcel reference points for TP-3 FP-118 and TP-4 FP-134 to narrow nearby roads: TP-3's nearest local road is an unnamed residential OSM segment about 74.7 m from the parcel anchor, while TP-4's nearest named road is Vasna–Bhayli Main Road about 133.9 m away; a mapped 5.31 m segment of that road overlaps a conditioning-sensitive 10 ha terrain corridor. These are candidate inspection roads, not roads confirmed flooded by the article, and the parcel coordinates are not flood-event GPS. A spatial cross-check found the N5 road-reference point about 278.5 m from the nearest conditioning-sensitive 10 ha terrain-derived road corridor, 925 m from the nearest sensitive 100 ha road corridor, 1.83 km from the nearest stable corridor, and 1.16 km from the nearest mapped OSM waterway. The event point does not coincide with the current terrain-corridor intersections. This does not negate the reported waterlogging; it flags a likely gap between the coarse terrain screening and local road-drainage processes. The mapped OSM hydrology inventory contains only seven line features and is explicitly incomplete, so unrecorded roadside drains remain possible. These distances are not hydraulic connectivity or measured flood extent. These sources provide different levels of spatial specificity and are not treated as equivalent evidence.

The Savar worked event is now represented in the GIS as a separate reported-event landmark, nearest N5 road reference and OSM road-edge segment, with source and geolocation caveats. The Bhayli study contains OpenStreetMap road and healthcare-facility context, terrain/hydrology screening, candidate road-investigation zones and a hypothetical mapped-ford closure test. In that graph stress test, ten healthcare destinations remained reachable after the mapped ford was removed, while shortest-route distances increased by approximately 109–275 m. This demonstrates how the system can quantify conditional access consequences. It is not evidence that the ford flooded or was closed in a real event.

Three candidate upstream D8 basins were delineated under four terrain-conditioning scenarios. Two nearby candidates produce almost coincident basins under some scenarios, but their estimated areas change dramatically with depression-filling assumptions. We therefore treat the outputs as terrain-derived screening and sensitivity evidence, not validated watersheds or design catchments.

No verified event-specific flood extent, field-measured road water depth, confirmed culvert condition or calibrated hydraulic model is currently established. Gujarat rainfall telemetry was rejected for design use due to quality concerns; the regional IDF capture is not a site-calibrated design storm. The system does not claim to predict a future flood.

## 6. Prototype

The web prototype demonstrates the operational logic using synthetic test readings. An operator can add samples, change illustrative thresholds, observe the alert state, simulate a sensor outage, acknowledge an advisory, record a demonstration field-check step and reveal the precomputed hypothetical Bhayli closure result. The current browser prototype does not dynamically recalculate the road graph; it presents the documented output from the earlier network analysis. It clearly labels synthetic input and does not change a real road status or send public warnings.

This digital prototype demonstrates the workflow and the integration between monitoring logic and network consequences. It does not represent a deployed sensor, live data feed or field-validated warning service.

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
- OpenStreetMap / Mapcarta, mapped National Mushroom Development and Extension Center landmark location used only as a geocoding reference: https://mapcarta.com/N5263010121
