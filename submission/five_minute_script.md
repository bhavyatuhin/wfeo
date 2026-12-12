# R-ACCESS — Five-minute presentation script

**Target runtime:** 5:00  
**Language:** English (if recording in another language, add checked English subtitles)  
**Status:** final recording draft; replace screen references only after testing the actual build  
**Non-negotiable:** keep synthetic readings, hypothetical closures, modelled population and unverified facilities explicitly labelled.

| Time | Visual | Narration |
|---|---|---|
| 0:00–0:30 | Opening: two study areas, title, one road-to-healthcare graphic | “A road does not need to be destroyed to disconnect a community. A short water-related disruption can lengthen journeys to healthcare. R-ACCESS connects local risk evidence to a human-verified transport decision and measures what a road disruption could mean for essential-service access.” |
| 0:30–1:00 | Architecture: screen → monitor → verify → assess access → communicate/recover | “Our central design rule is simple: a sensor alert never closes a road. R-ACCESS combines GIS screening, a proposed low-cost water-level node, data-quality checks, an authorised human decision and road-network impact analysis. It is designed around robustness, redundancy, resourcefulness and rapidity.” |
| 1:00–1:35 | Alert state diagram; show synthetic banner and UNKNOWN state | “The proposed node measures water level against a surveyed reference. The prototype checks timestamps, repeated samples and data freshness. Stale data or feed loss becomes UNKNOWN, never safe. The readings shown here are synthetic demonstrations; there is no live sensor connection, and thresholds still require site calibration and authority approval.” |
| 1:35–2:25 | Savar evidence map, landmark proxy, selected N5 link, route impact panel | “In Savar, a 6 October 2023 report describes waterlogging-related vehicle disruption near a named N5 landmark. Our mapped point is a landmark proxy, not event GPS. We tested a hypothetical removal of the nearby 111-metre road segment. In that model, 30 of 95 mapped healthcare routes become longer, with a median detour of about 323 metres; all 95 remain reachable. This is a reproducible stress test, not a claim that the road was actually closed.” |
| 2:25–3:05 | Comparative population-weighted access and redundancy chart; then Bhayli map | “Across the two separate study circles, the free-flow OSM model connects 99.98 percent of Savar and 99.62 percent of Bhayli modelled population weight to at least one mapped healthcare feature. But 21.2 percent in Savar and 47.6 percent in Bhayli have only one edge-disjoint route. These are modelled network results, not verified real-world access or proof that alternate roads survive the same flood. Bhayli's mapped-ford closure is also hypothetical: ten destinations remain reachable, while routes lengthen.” |
| 3:05–3:35 | Catchment sensitivity chart and topology audit | “Terrain screening in Bhayli changes sharply with depression-filling assumptions. Six exact road-waterway geometry intersections and 93 proximity-only pairs were identified, but none is field-verified as a hydraulic crossing. The right conclusion is a ranked inspection lead, not a flood prediction. Our evidence register keeps that distinction explicit.” |
| 3:35–4:35 | Actual browser demo: choose study area; select a screened road; show route map and facility matrix; export JSON and CSV; show synthetic monitor stale/outage -> UNKNOWN | “Now the working prototype. I select a screened road link and the browser recomputes alternate routes, facility reachability and population-weighted access from the committed datasets. I can search the facility impact matrix and export the scenario assumptions and facility-level results. The separate Operations panel can run a fixed Savar or Bhayli backend reference scenario. Finally, the synthetic monitor demonstrates that stale readings and feed outages force UNKNOWN. These inputs are not connected to routing, and the closure remains hypothetical.” |
| 4:35–5:00 | Hardware BOM, staged pilot graphic, closing title | “A one-site hardware concept has an indicative component planning range of about ₹7,200 to ₹8,700, excluding installation, connectivity and commissioning. The next step is a supervised pilot with surveyed levels, calibrated thresholds, verified facilities and measured alert performance. R-ACCESS is a reproducible proof of concept for keeping essential-service access visible when roads are disrupted.” |

## Recording acceptance checklist

- Record the real running application from a clean browser; do not substitute mockups or archived screenshots for live interactions.
- Show a successful road-link selection, recomputed route/facility impact, and working JSON and CSV exports.
- Keep the synthetic-data banner visible; show stale reading and feed outage each changing the state to UNKNOWN.
- Do not imply the synthetic monitor drives the routing engine or that the fixed backend scenarios are live flood observations.
- Keep the Savar point labelled as a media-location landmark proxy and the road removal labelled hypothetical.
- Keep population figures labelled as modelled WorldPop demand weights and mapped-OSM healthcare reachability.
- Do not imply the mapped healthcare facilities are independently verified or that network distances are observed travel times.
- Do not show false live feeds, false endorsements, simulated field photographs or invented testimonials.
- Use original visuals and properly licensed music/footage only.
- If any speech is not English, include checked English subtitles.
- Time the final exported video to 5:00 or less and watch the complete export before uploading.
- Confirm the final team names/roles and required consent before including introductions or the team photo.
