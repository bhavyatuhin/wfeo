# R-ACCESS — Five-minute presentation script

**Target runtime:** 5:00  
**Language:** English (if recording in another language, add English subtitles)  
**Status:** draft; update screen references after final prototype recording  
**Rule:** do not imply that synthetic prototype readings are live, or that mapped/terrain-derived evidence proves an observed flood.

| Time | Visual | Narration |
|---|---|---|
| 0:00–0:30 | Opening map: Bhayli and Savar shown as separate study areas; title R-ACCESS | “A road does not need to be destroyed to disconnect a community. A short water-related disruption can lengthen journeys to healthcare and other essential services. Our challenge is to connect local evidence to an accountable transport response.” |
| 0:30–1:00 | R-ACCESS architecture: risk knowledge → sensing → verification → access analysis → recovery | “R-ACCESS is a Resilient Access Continuity and Early-warning Support System. It combines GIS site screening, a proposed low-cost water-level node, human verification, road-network analysis and a recovery workflow. It addresses robustness, redundancy, resourcefulness and rapidity. A sensor advisory is never an automatic road closure.” |
| 1:00–1:45 | Sensor/gateway diagram; show alert states and UNKNOWN state | “A non-contact sensor measures distance to the water surface. After a surveyed reference datum is established, the system can estimate local water level. Timestamp, range, repeated samples, node health and data freshness are checked before an advisory is raised. Site thresholds require local engineering and authority approval. Missing data is UNKNOWN, never safe.” |
| 1:45–2:35 | Savar map: 2023 N5 event landmark, matched segment, SW69 gauge point, then route result | “In Savar, a 2023 report describes waterlogging-related traffic disruption near Savar bus stand on N5. The mapped landmark is about 57 metres from the selected OSM road segment, so this is a location proxy, not event GPS. We also identified BWDB's tidal Dhaleswari gauge SW69 about 1.55 kilometres from our study centre. Its historical time series still needs to be obtained. Our hypothetical one-segment closure test finds that 30 of 95 mapped healthcare routes from the event-side endpoint become longer, with a median detour of about 323 metres. All 95 remain reachable. This is not an observed road closure.” |
| 2:35–3:15 | Bhayli map: TP-3/TP-4 candidate roads and recent event references; ford closure result | “In Bhayli, reports from 2019 and 2026 describe recurring waterlogging; a July 2026 report says 24 people were evacuated from waterlogged areas, and an August report describes VMC pump deployment where stormwater infrastructure was incomplete. Those newer reports are area-level, not geocoded. Our separate hypothetical mapped-ford test keeps ten healthcare destinations reachable but increases route distances by roughly 109 to 275 metres.” |
| 3:15–3:45 | Catchment sensitivity chart followed by Bhayli road/waterway topology summary | “Terrain-derived catchments change sharply with depression-filling assumptions. A separate OSM topology audit found six exact geometry intersections and 93 proximity-only pairs, but zero field-verified crossings or hydraulic links. None of the three P1 sites has an exact mapped intersection within 500 metres. These are investigation leads, not verified drainage connections.” |
| 3:45–4:30 | Browser recording: search a screened road by OSM way ID, select it and show recalculated routes/matrix; export JSON/CSV; in Operations run the fixed Savar N5 or Bhayli ford server scenario; briefly show synthetic monitor, stale-input → UNKNOWN and feed outage → UNKNOWN | “The operator can select a screened road link and recalculate alternate routes, facility reachability and population-weighted access. The facility matrix can be searched or filtered, and the export records its assumptions and ranking rule. The Operations panel also runs a fixed Savar or Bhayli reference scenario through the backend, showing graph diagnostics and both travel directions; if the service or inputs are unavailable, it fails visibly. These are hypothetical closures, not observed floods. A stale sample or feed outage forces UNKNOWN. Sensor readings remain synthetic and are not connected to the road graph.” |
| 4:30–4:50 | Indicative BOM and deployment checklist | “A one-site hardware concept uses commercially available components. Our preliminary hardware planning range is about seven thousand two hundred to eight thousand seven hundred Indian rupees, before installation, connectivity and commissioning. Final sizing requires a site survey and measured power tests.” |
| 4:50–5:00 | Return to architecture and title | “R-ACCESS links local evidence, monitoring, accountable decisions and service continuity. It is a reproducible proof of concept, with field calibration and a supervised pilot as the next validation gates.” |
## Recording checklist

- Record the actual deployed prototype UI from a clean browser; do not use a fabricated dashboard mockup.
- Keep the synthetic-data banner visible during the demonstration.
- Show a stale sample and a sensor outage each changing the state to UNKNOWN.
- Do not show any false live feed, false endorsement, simulated field photograph or invented user testimonial.
- Use original visuals and properly licensed music/footage only.
- If any speech is not English, include checked English subtitles.
- Time the final export to 5:00 or less.
- Add team member introductions only after the final registered team and role details are confirmed.
