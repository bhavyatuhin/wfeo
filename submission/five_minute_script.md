# R-ACCESS — Five-minute presentation script

**Target runtime:** 5:00  
**Language:** English (if recording in another language, add English subtitles)  
**Status:** draft; update screen references after final prototype recording  
**Rule:** do not imply that synthetic prototype readings are live, or that mapped/terrain-derived evidence proves an observed flood.

| Time | Visual | Narration |
|---|---|---|
| 0:00–0:30 | Opening map: Bhayli and Savar shown as separate study areas; title R-ACCESS | “A road does not need to be destroyed to disconnect a community. A single water-related disruption at a transport pinch point can lengthen journeys to healthcare and other essential services. Our challenge is to turn local warning information into a practical, accountable transport response.” |
| 0:30–1:00 | R-ACCESS architecture: risk knowledge → sensing → verification → access analysis → recovery | “R-ACCESS is a Resilient Access Continuity and Early-warning Support System. It combines GIS-based site screening, a low-cost water-level monitoring concept, human verification, road-network analysis and a recovery workflow. It addresses the four resilience dimensions: robustness through data checks, redundancy through alternate routes and fallback communications, resourcefulness through local maintenance, and rapidity through a clear response workflow. The system does not make an unverified sensor reading an automatic road closure.” |
| 1:00–1:50 | Technical design diagram; show sensor node, gateway, data-quality checks and alert states | “At a selected road low point, a non-contact sensor measures distance to the water surface. Once the mounting height and reference datum are surveyed, the system can estimate local water level. Timestamp, range, repeated samples, node health and data freshness are checked before an advisory is raised. Site thresholds must be set by qualified local review. Missing data is shown as unknown, never safe.” |
| 1:50–2:35 | Savar map: reported event landmark and highlighted N5 road segment | “We have identified a specific reported road-waterlogging event inside our Savar study circle. On 6 October 2023, Dhaka Tribune reported traffic disruption from waterlogging in front of the Mushroom Development Institute near Savar bus stand on the Dhaka–Aricha Highway, N5. We mapped the named landmark and measured the nearest mapped N5 centreline at about 57 metres. That is a geolocation proxy, not a surveyed flood coordinate or depth.” |
| 2:35–3:10 | Bhayli map: TP-3/TP-4 area-level report anchors and nearby candidate roads | “For Bhayli, a 2019 report identifies recurring waterlogging in TP-3 and TP-4, linked to incomplete drainage. We mapped representative RERA parcel anchors and nearby roads. The nearest named road to the TP-4 anchor is Vasna–Bhayli Main Road, about 134 metres away, and a short part intersects a terrain-sensitive corridor. These are inspection candidates, not roads proven flooded by the report.” |
| 3:10–3:35 | Bhayli healthcare network result panel | “Our separate Bhayli network stress test removes one mapped ford link. Ten healthcare destinations remain reachable, but shortest-route distances increase by roughly 109 to 275 metres. This is a hypothetical network result, not evidence that the ford flooded or was actually closed.” |
| 3:35–3:55 | Catchment sensitivity chart/table | “We tested three candidate upstream drainage areas under four terrain-conditioning scenarios. The results vary sharply with depression-filling assumptions. We do not call these validated watersheds or use them to claim design discharge. The analysis tells us where field verification is most important.” |
| 3:55–4:30 | Live screen recording of Operations tab: add synthetic readings, show warning, acknowledge, demo field check, show precomputed route result, outage then unknown | “This is our digital prototype. These readings are synthetic test inputs, not live sensor data. Three of the last five valid samples are required before a watch or warning state appears. The operator acknowledges the advisory and records a demonstration field-check step. The Bhayli closure result is precomputed; this browser demo does not dynamically recalculate routes. If the sensor feed is lost, the status becomes unknown.” |
| 4:30–4:50 | Indicative BOM and deployment stages | “A one-site hardware concept uses commercially available components. Our preliminary hardware planning range is about seven thousand two hundred to eight thousand seven hundred Indian rupees, before installation, connectivity and commissioning. Final sizing requires a site survey and measured power tests.” |
| 4:50–5:00 | Closing architecture and title | “R-ACCESS links local evidence, monitoring, accountable decisions and service continuity. It is a reproducible research foundation and digital proof of concept, with field calibration and a supervised pilot as the next validation gates.” |

## Recording checklist

- Record the actual deployed prototype UI from a clean browser; do not use a fabricated dashboard mockup.
- Keep the synthetic-data banner visible during the demonstration.
- Show the sensor outage changing the state to UNKNOWN.
- Do not show any false live feed, false endorsement, simulated field photograph or invented user testimonial.
- Use original visuals and properly licensed music/footage only.
- If any speech is not English, include checked English subtitles.
- Time the final export to 5:00 or less.
- Add team member introductions only after the final registered team and role details are confirmed.
