# Final-day submission scorecard — WFEO 2027 Challenge 4

**Review date:** 12 December 2026  
**Repository revision reviewed:** `0ffb4ce2b216d2179b9ae9585320b57217e717cc`  
**Purpose:** distinguish demonstrated strengths from submission blockers; this is not a claim that the entry is complete.

## Executive judgement

R-ACCESS has a stronger-than-typical digital engineering prototype and a substantial reproducible GIS/network analysis. Its most defensible differentiator is the chain from location-specific hazard evidence, through explicit human verification, to population-weighted essential-service access consequences under a hypothetical road disruption.

The main award risk is **proof and presentation**, not missing software volume. The repository is unusually careful about uncertainty, but the judges must be able to see one coherent, working, useful result in five minutes. Do not try to present every pipeline or both case studies at equal depth.

## Score against the published Challenge 4 criteria

The published weights are Innovation 15%, Engineering Design 20%, Feasibility 20%, Affordability/Sustainability 15%, Inclusion/Scalability/Impact 20%, and Prototype/Demonstration 10%. Source: https://worldengineeringday.net/hackathon/2027-challenge-4/

| Criterion | Current evidence | Remaining weakness | Last-day action |
|---|---|---|---|
| Innovation & creativity (15%) | Human-verified alert-to-action chain; network recomputation; two contrasting study contexts | Novelty is buried under many GIS audits and features | Lead with the key idea: an alert never closes a road; a verified disruption triggers an auditable access-impact assessment |
| Engineering design & technical quality (20%) | Directed road graphs, topology QA, population weighting, scenario exports, fail-closed alert states, API and browser workflows | Physical sensor is a proposal, not a tested device; some evidence layers are proxies | Show architecture and one actual live prototype run; label synthetic and hypothetical inputs on screen |
| Feasibility & implementation (20%) | Component-level BOM, indicative cost, deployment/maintenance discussion, staged pilot | No field installation, measured power budget, authority partner, or calibrated threshold | Present a modest one-site pilot plan with explicit commissioning/maintenance gates; do not imply procurement-ready design |
| Affordability & sustainability (15%) | Indicative hardware subtotal around ₹5,716; planning range ₹7,216–₹8,716 excluding installation and other costs | Desktop listing estimates, not supplier quotations or total lifecycle cost | State exactly what the estimate excludes and how modular repair/replacement works |
| Inclusion, scalability & impact (20%) | Focus on healthcare access; modelled population-weighted analysis; local-language/multi-channel design intent | No beneficiary interviews, service capacity verification, or measured outcomes | Explain who benefits and how non-smartphone users are included; state that impact is a target, not measured |
| Prototype & demonstration (10%) | Working browser-side link selection/recomputation, fixed backend scenarios, synthetic alert state machine, JSON/CSV exports | Recording is still a draft; no evidence in repo that the final clean-browser demo/video has been captured and checked | Record the real application, show a successful route recomputation and export, show stale/outage -> UNKNOWN, keep synthetic banner visible |

## Strongest defensible results to foreground

- Savar 2025 WorldPop modelled demand is approximately 362,680; Bhayli is approximately 73,124. These are gridded model estimates, not census counts.
- In the free-flow directed OSM network baseline, 99.98% of Savar and 99.62% of Bhayli modelled population weight can reach at least one mapped healthcare feature. The associated modelled mean nearest-care times (1.49 and 1.78 minutes) are routing outputs under assumed speeds, **not observed journeys or emergency response times**.
- Edge-disjoint route analysis finds 21.2% of Savar and 47.6% of Bhayli reachable population weight has only one edge-disjoint route. This is topological redundancy, not proof that alternate routes survive the same flood.
- Savar's reported 6 October 2023 N5 incident supports waterlogging-related vehicle disruption near a named landmark. The mapped point is a landmark proxy; the selected road-edge removal is hypothetical. In that scenario, 30 of 95 mapped healthcare routes become longer, median detour 322.77 m, and none become newly unreachable.
- Bhayli's mapped-ford removal is also hypothetical: ten healthcare destinations remain reachable and routes lengthen. It is not evidence that the ford flooded or was closed.
- The Bhayli terrain-derived catchments are highly sensitive to depression-filling assumptions. This is useful evidence that the current DEM is a screening tool, not a validated watershed model.

Keep these numbers attached to their study area, data vintage, network version and scenario assumptions. Do not combine the two populations into a single total or call modelled reachability observed access.

## Critical submission blockers — do not confuse with code tasks

1. **Final video:** the five-minute script and runbook are drafts. A successful CI run is not a video demonstration. The actual recording must show the running application and successful outputs.
2. **Written submission and video consistency:** the current draft must match the final screen recording, current result tables and exact prototype capabilities.
3. **Team/Zealous fields:** verify the registered team has 3–5 members and an eligible engineering-student/young-engineer lead. Check every required name, role and declaration. If any member is under 18, confirm the required parent/guardian consent is handled through the official process.
4. **Team photo and media rights:** use the real team photo and original/licensed visuals/audio. No fabricated endorsements, field photos or user testimonials.
5. **Actual submission:** verify the Zealous confirmation/receipt. A repository commit, merged PR, or successful deployment is not a submitted competition entry.

The official page lists the deadline as **12 December 2026, 23:59 UTC** (13 December 2026, 05:59 Bangladesh time). Confirm the live Zealous form's deadline and timezone before relying on this conversion.

## Scientific limitations that cannot honestly be repaired overnight

- No event-scale Sentinel-1 flood classification; no event-date image for Savar and no suitable dated event anchor for the Bhayli TP-3/TP-4 report.
- No surveyed flood depth, road passability observation, drain/culvert invert survey, calibrated hydraulic model, or measured water-level time series.
- No live sensor-to-routing connection; the monitor uses synthetic/manual readings and session-only state.
- No independent facility-by-facility reconciliation or facility capacity/operating-status validation.
- No completed official Census workbook extraction and spatial crosswalk for Bhayli; no matched BBS administrative benchmark for Savar.
- Study circles are project-defined analytical extents, not official municipal boundaries.

Do not attempt to erase these gaps with stronger wording, synthetic observations, guessed population values, or visualisations that look like measurements.

## Recommended five-minute narrative

1. **Problem (30 s):** a short water-related road disruption can damage access to essential services.
2. **Core innovation (30 s):** R-ACCESS separates sensor advisory, human verification and authorised road action.
3. **Engineering chain (60 s):** proposed low-cost node -> data-quality/freshness checks -> UNKNOWN on stale/outage -> human verification -> network impact.
4. **One strongest case (75 s):** Savar N5 reported incident, location-proxy caveat, reproducible hypothetical route impact. Use Bhayli as a short transferability comparison, not an equally validated second flood case.
5. **Live prototype (75 s):** select a road link, recompute routes and facility access, inspect matrix, export JSON/CSV; then show synthetic monitor's UNKNOWN failure state.
6. **Feasibility and close (30 s):** indicative hardware cost, one-site pilot gates, who benefits, and what must be validated next.

## Final acceptance gate

The entry is ready to submit only when all are true:

- [ ] Final English written submission is the actual file uploaded.
- [ ] Final video is no longer than five minutes, plays correctly, and shows the real prototype.
- [ ] Synthetic-data and hypothetical-closure labels remain visible/audible.
- [ ] A successful browser-side route recomputation and JSON/CSV export are shown.
- [ ] Stale reading and feed outage both produce UNKNOWN.
- [ ] Team photo, member details, eligibility and required consent are complete.
- [ ] All Zealous fields are complete and a submission receipt is saved.

**Priority rule:** if time is short, finish the real demo/video and the official submission first. More repository validators will not compensate for a missing video or an unsubmitted entry.
