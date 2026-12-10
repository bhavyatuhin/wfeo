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
| 3:15–3:40 | Catchment sensitivity chart/table | “We tested candidate upstream D8 basins under four terrain-conditioning scenarios. The results vary sharply with depression-filling assumptions. We treat them as screening and sensitivity evidence, not validated watersheds or design discharge.” |
| 3:40–4:30 | Browser recording: show synthetic alert and outage → UNKNOWN; switch to Network Analysis to select a hypothetical link and inspect the facility matrix; run one fixed Savar/Bhayli backend scenario and show its returned matrix/export controls | “This is the working digital prototype. The water-level samples are synthetic, not live sensor data, and the illustrative thresholds are not calibrated. A feed outage produces UNKNOWN, never safe. The Network Analysis workspace recalculates route and facility impacts when an operator selects hypothetical road links. Separately, the Operations panel can run a fixed Savar or Bhayli reference scenario through the backend, which rebuilds the road graph and returns a searchable facility impact matrix with JSON and CSV exports. These are hypothetical network tests, not confirmed road closures.” |
| 4:30–4:50 | Indicative BOM and deployment checklist | “A one-site hardware concept uses commercially available components. Our preliminary hardware planning range is about seven thousand two hundred to eight thousand seven hundred Indian rupees, before installation, connectivity and commissioning. Final sizing requires a site survey and measured power tests.” |
| 4:50–5:00 | Return to architecture and title | “R-ACCESS links local evidence, monitoring, accountable decisions and service continuity. It is a reproducible proof of concept, with field calibration and a supervised pilot as the next validation gates.” |
## Recording checklist

- Record the working prototype from a clean browser with the API reachable; a local run is acceptable if no public deployment has been verified. Do not imply that a local recording is a public deployment.
- Keep the synthetic-data banner visible during the demonstration.
- Show the sensor outage changing the state to UNKNOWN.
- Show the backend scenario result is recomputed on demand and the facility matrix/export controls; do not describe it as a live sensor feed.
- Do not show any false live feed, false endorsement, simulated field photograph or invented user testimonial.
- Use original visuals and properly licensed music/footage only.
- If any speech is not English, include checked English subtitles.
- Time the final export to 5:00 or less.
- Add team member introductions only after the final registered team and role details are confirmed.
