# WFEO 2027 Challenge 4 — Submission Execution Plan

**Plan version:** 1.0  
**Prepared:** 2026-12-07  
**Submission deadline:** 2026-12-12 23:59 UTC (2026-12-13 05:59 Bangladesh time)  
**Challenge:** Resilient Urban and Territorial Transport Systems  
**Repository:** https://github.com/bhavyatuhin/wfeo

This is the controlling plan for the final submission sprint. It replaces the older open-ended phase sequence where that sequence conflicts with the fixed hackathon deadline. Work is prioritised against the published judging rubric and the three required engineering outputs.

---

## 1. Executive decision

### Proposed solution

**R-ACCESS — Resilient Access Continuity and Early-warning Support System**

R-ACCESS is a low-cost, human-supervised transport-continuity system for communities where water-related road disruption can isolate people from healthcare and other essential services.

It combines:

1. **Evidence-led corridor screening:** map the road network, essential facilities, terrain-derived drainage indicators and known data gaps. Screening identifies locations to inspect; it does not declare roads flooded.
2. **Local water-level monitoring concept:** a simple roadside water-level node (ultrasonic or equivalent level sensor, microcontroller, protected enclosure, power source and a communications option) supplies timestamped readings. Site thresholds must be set after local survey and authority review.
3. **Incident and decision workflow:** validate incoming readings, show data freshness/quality, apply configurable alert bands with hysteresis, and require human confirmation before a road is marked closed.
4. **Access-continuity response:** model a confirmed or hypothetical road-link closure, identify alternate routes to essential facilities, quantify detours and flag facilities whose access deteriorates.
5. **Recovery workflow:** record inspection, reopening and post-event review so that the next response is better informed.

The differentiator is not another flood map or an unverified AI prediction. It is the connection between local monitoring, transparent incident verification, network consequences and practical response actions.

### Challenge 4 resilience framing — the 4Rs

The official brief highlights robustness, redundancy, resourcefulness and rapidity as a useful resilience lens. The submission must explicitly show how R-ACCESS addresses each dimension:

- **Robustness:** quality-checked repeated measurements, surveyed reference datum and human verification.
- **Redundancy:** alternate road access, alternate communications where approved, store-and-forward and manual reporting.
- **Resourcefulness:** modular repairable components, local caretaker/operator roles and a staged low-cost pilot.
- **Rapidity:** timestamped monitoring, clear alert states, fast route-impact analysis and documented reopening.

These are design contributions. Do not claim measured performance until a pilot provides uptime, latency, repair-time and route-availability evidence.

### Demonstration boundary

The current digital prototype demonstrates synthetic/manual alert testing and hypothetical road-network disruption. The browser Network Analysis workspace recalculates operator-selected link closures, alternate routes, facility impacts and population-weighted access from committed datasets. The Operations workspace can invoke the FastAPI service to recompute the two fixed Savar N5 and Bhayli ford reference scenarios on demand, then inspect and export facility-level results. The synthetic sensor, thresholds and field-check step remain demonstrations only; there is no live sensor, persistent incident database, field-validated warning service or authority-confirmed closure. A physical sensor remains a proposed component unless an actual unit is built and tested.

### Case-study strategy

- **Bhayli, Vadodara, India:** primary worked engineering case because it currently has the strongest road-network, healthcare-access, ford-closure and candidate drainage investigation.
- **Savar, Bangladesh:** independent transferability case, not a merged or equally complete validation case. Its current road-network and service-access analysis is less mature.
- Never combine raw observations, catchments, network metrics or scores across the two locations. Any comparison must state differences in data completeness, scale and assumptions.

---

## 2. What WFEO requires

The official Challenge 4 page requires a response to disruption from shocks and chronic stresses, with practical, affordable solutions. It explicitly invites flood sensors, road/bridge monitoring, predictive maintenance, community early warning and rapid infrastructure assessment.

### Required engineering outputs

| Required output | What our submission must contain | Current position |
|---|---|---|
| Technical design | System architecture, component description, data flow, alert logic, human decision points, network-continuity workflow and deployment diagram | Research platform, browser-based selected-link scenario engine and backend-connected Operations demonstrator are implemented; no live sensor or persistent incident service is claimed |
| Feasibility study | Technical feasibility, itemised indicative cost, maintenance, staffing, communications, installation, risks and staged implementation | Not yet complete; costs must be sourced or clearly labelled estimates |
| Small prototype | A working digital or physical model showing the proposed system in operation | A working digital prototype now combines synthetic alert-state testing, browser-side multi-link route recomputation, backend recomputation of two fixed reference scenarios, facility-impact matrices and JSON/CSV exports |

### Submission package

- English written submission.
- Five-minute video; if spoken in another language, English subtitles are required.
- Team photograph.
- Upload through the official Zealous submission page.
- Team must have 3–5 members and be led by an engineering student or young engineer under 30. Cross-country and cross-institution teams are permitted.
- AI assistance is permitted, but generated material must not misrepresent feasibility or evidence. Use original or properly licensed media.

**Administrative gate (not yet verified):** no final registered roster or eligible team lead is recorded in the project files. Lock a 3–5-person team and confirm the lead is an engineering student or young engineer under 30 by **9 December**; confirm individual registration and participant details. Any participant under 18 needs the required parent/guardian consent. The team photo must be ready by 10 December. This repository cannot verify Zealous registration or participant identity. The public brief does not expose the exact Zealous field-level word limits or accepted file-size/format constraints; these must be checked in the live submission form before final export. Do not invent a word limit.

---

## 3. Judging strategy and evidence of readiness

| WFEO criterion | Weight | What judges need to see | Evidence / gap |
|---|---:|---|---|
| Innovation and creativity | 15% | A joined-up monitoring → verification → access-continuity workflow, not only a map | R-ACCESS architecture plus working synthetic alert, browser-side disruption analysis and backend scenario recomputation; field deployment remains proposed |
| Engineering design and technical quality | 20% | Traceable inputs, clear algorithms, robust network analysis, alert logic, uncertainty and tests | Existing GIS/network foundation and CI; catchment sensitivity and field verification remain limitations |
| Technical feasibility and practical implementation | 20% | Real components, deployment steps, operating roles, communications fallback and maintenance | Component architecture can be specified; installation site, threshold calibration and authority approval are not established |
| Affordability and sustainability | 15% | Transparent bill of materials, low-power design, repairability, recurring costs and lifecycle assumptions | An indicative hardware BOM exists; site-specific installation, power sizing, connectivity, commissioning, maintenance and lifecycle costs remain incomplete |
| Inclusiveness, scalability and societal impact | 20% | Essential-service access, vulnerable-user considerations, local language/accessibility, replicable deployment | Bhayli healthcare detour analysis exists; population denominators, stakeholder validation and Savar parity are missing |
| Prototype functionality and demonstration | 10% | A judge can operate the prototype and see a complete incident response | Working browser analysis, backend reference-scenario recomputation, searchable facility matrix and JSON/CSV exports; synthetic sensor and field-check steps are clearly labelled |

### Honest current standing

**Strong foundations**
- Public, reproducible codebase with a passing backend/frontend CI pipeline.
- Two separate candidate study areas and a documented evidence-class model.
- OSM road/facility context, terrain and hydrology-derived screening.
- Bhayli road-network and healthcare accessibility baseline.
- A hypothetical mapped-ford closure test in which ten healthcare destinations remain reachable but shortest routes become longer.
- Four-scenario D8 catchment delineation for three Bhayli candidate road sites, with sensitivity and overlap explicitly reported.
- Rainfall source-quality review that rejects unreliable telemetry for design use.
- Browser-side multi-link route recomputation, alternative routes, facility accessibility matrix, population-weighted access and transparent intervention ranking.
- Backend-connected Savar/Bhayli reference-scenario recomputation with graph diagnostics, bidirectional facility impacts, searchable server matrix and JSON/CSV exports.

**Material weaknesses that prevent a winning claim today**
- No verified event-specific observed flood extent or field-confirmed road closure.
- No surveyed culvert/drain, water depth, road level or drainage capacity.
- Bhayli candidate catchments are highly sensitive to DEM depression conditioning; they are not design catchments.
- Savar's network/service analysis is not yet comparable to Bhayli.
- No validated population-impact estimate.
- An indicative hardware BOM exists, but installation labour, site-specific power sizing, connectivity, commissioning, maintenance and lifecycle costs remain incomplete.
- The digital workflow is now functional, but sensor input remains synthetic, field verification is only a demonstration step, the event log is session-only, and the backend supports two fixed reference scenarios rather than arbitrary operator-submitted closure sets.
- No evidence of a physical sensor deployment or field trial.

**Position:** a working digital proof of concept with a credible evidence base, but not a validated operational warning service or a finished competition package. The remaining high-risk gaps are field/authority validation, persistent incident records, deployment evidence and final media/administrative submission checks. Do not claim field validation, live monitoring, flood prediction, design discharge, verified savings or quantified lives saved.

---

## 4. Engineering method and claim controls

Every result must be labelled as one of:

- **Observed:** dated measurement or independently sourced event record.
- **Mapped context:** OSM roads, facilities, waterways and mapped structures.
- **Terrain-derived screening:** DEM-based relative elevation, flow routing, accumulation or candidate catchment.
- **Modelled scenario:** explicit assumed closure, alert threshold or route change.
- **Proposed design:** hardware, operating procedure or intervention not yet deployed.
- **Synthetic demonstration input:** test data created only to exercise the prototype.

### Current Bhayli catchment finding

The three candidate outlets were delineated under 0.5 m, 1 m, 2 m and unlimited depression-filling scenarios. C694 and C370 range from less than 2 ha at 0.5 m fill to roughly 538–720 ha at 1–2 m and over 6,200 ha under unlimited fill. Their basins nearly coincide under 1–2 m/unlimited scenarios. This is a model-sensitivity warning, not a validated watershed estimate. No design runoff or discharge calculation may use these areas until the physical drainage route and outlet are corroborated.

### Network impact finding

The mapped-ford closure experiment is a **hypothetical graph stress test**. Ten healthcare destinations remained reachable in the tested graph, while shortest routes lengthened by approximately 109–275 m. It demonstrates a method for measuring detour consequences; it does not establish a real ford closure, real flood event or emergency-vehicle travel time.

### Decision rules

- A terrain indicator can prioritise field inspection; it cannot itself trigger a real road closure.
- A single sensor reading cannot automatically close a road. Require quality checks, repeated readings or corroboration, and a named human authority.
- Thresholds are site-specific and must be set after survey. Prototype defaults must be marked illustrative.
- Every alert must show source, timestamp, freshness, quality, confidence and operator status.
- A missing data feed is **unknown**, never automatically safe.
- Do not route emergency services over a road marked closed. Keep a manual override and audit log.
- All map outputs must show evidence class, date, resolution, source and limitations.

---

## 5. Work packages and exit gates

This is a deadline-driven sequence. A work package is not complete until its outputs are committed and its tests/checks pass.

### WP1 — Research and evidence audit
- Confirm official challenge requirements and submission format.
- Reconcile source register, retrieval dates, licences, study boundaries and LFS availability.
- Review Bhayli drainage sensitivity and the mapped-ford evidence.
- Build a concise evidence register separating observations, context, screening and scenarios.
- Identify any claim that cannot be supported and remove it from the pitch.

**Exit gate:** every number and map used in the submission traces to a file, method and evidence class.

### WP2 — Engineering design and feasibility
- Freeze R-ACCESS architecture and operating workflow.
- Specify sensor-node components and communications options without implying deployment.
- Define alert state machine, data-quality checks, human verification and closure/reopening authority.
- Prepare an itemised indicative bill of materials with source links, currency/date, assumptions and low/base/high cost range.
- Define maintenance, battery/power, calibration, enclosure, connectivity, training and ownership.

**Exit gate:** design can be built by a local team, cost assumptions are transparent, and operational responsibilities are clear.

### WP3 — Working digital prototype
- Implement and test the synthetic/manual sensor-input state machine, including minimum sample count, illustrative thresholds, feed outage and UNKNOWN state.
- Implement browser-side selected-link and multi-link network recomputation, alternative routes, facility accessibility matrix, population-weighted access and transparent intervention ranking.
- Connect the Operations workspace to the FastAPI scenario catalogue and fixed Savar/Bhayli recomputation endpoints; show returned graph diagnostics, bidirectional impacts and limitations.
- Provide searchable facility-level server results and JSON/CSV exports.
- Keep the DEMO / SYNTHETIC DATA banner visible and keep sensor inputs separate from network scenario assumptions.
- Preserve explicit failure states for unavailable API services or missing scenario inputs.

**Exit gate:** a fresh user can exercise the synthetic alert and UNKNOWN states, select a hypothetical road link and inspect the resulting facility impacts, then run a fixed backend reference scenario and export its results. CI must pass frontend typecheck, unit tests, build, browser E2E, backend tests and API smoke checks. The incident log remains session-only; no live sensor or persistent field-incident service is claimed.

### WP4 — Case-study analysis
- Complete the defensible Bhayli access-continuity worked example.
- Improve Savar only to the level supported by its available road/facility data; clearly disclose gaps.
- Avoid unsupported flood-exposure claims and avoid combining the two locations.
- Include sensitivity/uncertainty and a no-data scenario.

**Exit gate:** at least one case study has a reproducible baseline → disruption → access impact → response chain.

### WP5 — Submission writing and visuals
- Write an English technical submission with problem, users, design, method, results, limitations, feasibility, costs, maintenance, impact and scale-up.
- Produce a technical architecture diagram, prototype screenshots, case-study map and results charts from actual repository outputs.
- Prepare a five-minute script/storyboard and subtitles if needed.
- Prepare the team-photo asset and check all third-party media licences.

**Exit gate:** every statement in the written submission and video is traceable to evidence or explicitly labelled as a design proposal/assumption.

### WP6 — Final verification and upload
- Run backend tests, frontend typecheck/tests/build and data integrity checks.
- Verify deployed prototype and direct links from a clean browser.
- Check team eligibility, submission fields, video duration, subtitle language, image and file formats.
- Upload before the published deadline; retain submission confirmation.

**Exit gate:** all required Zealous fields are submitted and confirmation is saved.

---

## 6. Sprint control

| Date (Bangladesh time) | Required state |
|---|---|
| 7 Dec | Freeze the solution concept, judging matrix, evidence rules and execution plan |
| 8 Dec | Research audit closed; technical design and sourced cost framework drafted; team roster/lead eligibility checked; prototype workflow implemented |
| 9 Dec | End-to-end digital prototype functional; Bhayli case-study results integrated; final team roster locked |
| 10 Dec | Feasibility study, Savar transferability note, visuals, full written draft and team photo complete |
| 11 Dec | Video recorded/edited, subtitles checked, team photo and submission files prepared; full regression |
| 12 Dec | Final review, upload and confirmation well before 05:59 on 13 Dec Bangladesh time |

The sequence is deliberately aggressive. If evidence acquisition threatens the submission deadline, protect the working prototype and written engineering design first; do not replace missing evidence with invented results.

---

## 7. Final submission folder structure

The repository should converge on this package:

```
submission/
  written_submission.md
  bill_of_materials.csv
  five_minute_script.md
  storyboard.md
  evidence_register.csv
  figures/
  screenshots/
  captions/
  README.md

docs/
  TECHNICAL_DESIGN.md
  FEASIBILITY_STUDY.md
```

The technical design and feasibility study are maintained in `docs/` as the single sources of truth and linked from the submission folder. The final written submission may be exported to the format requested by Zealous. Keep source Markdown and CSV files for reproducibility.

---

## 8. Source of truth and change control

- This file controls deadline, deliverables, work-package order and judging alignment.
- `docs/RESEARCH_STATUS.md` controls numerical research findings and caveats.
- `SCIENTIFIC_METHOD.md` controls analytical methods and evidence language.
- `DATA_SOURCES.md` controls data provenance and licences.
- `PHASE_TRACKER.md` records execution status only; update it after each verified commit.
- Do not silently change a study boundary, evidence class, threshold or modelling assumption. Record the change and its effect.
- A green CI build proves code quality checks passed; it does not validate the physical model or research assumptions.

## Official references

- WFEO Challenge 4 brief: https://worldengineeringday.net/hackathon/2027-challenge-4/
- 2027 Hackathon overview, team rules and submission dates: https://worldengineeringday.net/hackathon/
- OSM attribution and licence: https://www.openstreetmap.org/copyright
