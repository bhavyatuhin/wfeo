# R-ACCESS: Resilient Access Continuity and Early-warning Support System

**WFEO 2027 Hackathon — Challenge 4: Resilient Urban and Territorial Transport Systems**  
**Submission draft · 7 December 2026 · English**

## 1. Problem

Water-related transport disruption can turn a local road failure into an access problem: a short closure may force longer journeys to healthcare and other essential services, while communities and local operators may lack timely, location-specific information about changing conditions. A map of potential exposure is not enough. A useful resilience system must connect risk knowledge, monitoring, human verification, communication and a practical response.

Our project studies two independent candidate areas: Bhayli, Vadodara (India) and Savar (Bangladesh). The current engineering analysis is more complete for Bhayli. We do not merge the two areas or present their data as equally validated.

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

Local documentary context supports the problem in both areas. The Government of Gujarat's Vadodara District Disaster Management Plan 2024–25 records a history of major district floods, and a 25 July 2024 report describes waterlogging and stranded school buses/vehicles in Bhayli. The 2024 Savar Municipality Climate Action Plan identifies heavy rainfall and waterlogging as important municipal hazards and highlights Wards 5, 6 and 9; its own overall ward exposure index is highest for Wards 6 and 9 (13.15 and 13.04 respectively). A 2023 report also documents waterlogging and transport disruption in Savar/Ashulia. These municipal indices are not R-ACCESS scores and have not been spatially joined to our project boundary. These sources justify the local problem context, but they are not georeferenced observations of our candidate roads or project boundaries.

The Bhayli study currently contains OpenStreetMap road and healthcare-facility context, terrain/hydrology screening, candidate road-investigation zones and a hypothetical mapped-ford closure test. In that graph stress test, ten healthcare destinations remained reachable after the mapped ford was removed, while shortest-route distances increased by approximately 109–275 m. This demonstrates how the system can quantify conditional access consequences. It is not evidence that the ford flooded or was closed in a real event.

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
