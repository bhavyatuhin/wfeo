# R-ACCESS — Technical Design

**Version:** 0.1 · **Prepared:** 2026-12-07 · **Status:** proposed system design; not a deployed installation

## 1. Design objective

R-ACCESS (Resilient Access Continuity and Early-warning Support System) is a low-cost, human-supervised system for detecting rising water at selected transport pinch points and helping local operators preserve access to essential services.

The system is designed around an operational chain:

**Know the risk → observe water conditions → verify an incident → assess network consequences → communicate action → inspect and reopen.**

This follows the four interrelated pillars of people-centred early warning systems: risk knowledge; monitoring and analysis; warning communication; and preparedness/response. A warning is not complete merely because a sensor has crossed a threshold; the information must reach an accountable person who can act. See the UNDRR/WMO Early Warnings for All framework: https://earlywarningsforall.org/site/early-warnings-all and https://www.undrr.org/words-into-action/guide-multi-hazard-early-warning.

## 1.1 Resilience logic: the 4Rs

The Challenge 4 brief discusses resilience through robustness, redundancy, resourcefulness and rapidity. R-ACCESS maps to each dimension as follows:

| Resilience dimension | R-ACCESS design contribution | Evidence boundary |
|---|---|---|
| **Robustness** | Repeated sensor samples, range/timestamp checks, surveyed site datum, human confirmation before closure | Robustness of a real installation is untested until field validation |
| **Redundancy** | Alternate road paths to essential facilities; optional alternate communications; store-and-forward and manual reporting fallback | The Bhayli ford result is a hypothetical graph test, not proof that an alternate route is safe in an event |
| **Resourcefulness** | Modular replaceable components, locally maintainable hardware, named caretaker/operator roles and low-cost pilot design | Local maintenance capacity and procurement are not yet confirmed |
| **Rapidity** | Timestamped ingestion, explicit alert states, rapid route-impact calculation and an auditable reopening workflow | No end-to-end latency or recovery-time target has yet been measured |

The four dimensions are design objectives, not achieved performance claims. Pilot evaluation should measure uptime and alert latency for robustness/rapidity, verified alternative-route availability for redundancy, and maintenance/repair time and local ownership for resourcefulness.

## 2. System boundary

### Included
- GIS-based screening of road pinch points and nearby essential facilities.
- One illustrative roadside water-level node and one receiving gateway.
- Timestamped, quality-checked water-level observations.
- Configurable threshold bands and stale-data detection.
- Human verification and road-status workflow.
- Road-network closure scenario and alternate-access assessment.
- Alert/event log and post-event review.

### Not claimed
- No automatic flood prediction or hydraulic simulation.
- No automatic authority to close a road.
- No live sensor network, field installation or calibration has been completed.
- No DEM-derived candidate catchment is treated as a validated design watershed.
- No route is guaranteed safe merely because it is available in OpenStreetMap.

## 3. Architecture

```
[Road / facility / terrain evidence]
                |
                v
[Candidate site screening + field survey]
                |
                v
[Water-level node]
  waterproof non-contact sensor
  microcontroller + local filtering
  power + enclosure
                |
      LoRa / cellular / Wi-Fi
                |
                v
[Gateway + ingestion API]
  timestamp + node ID
  range / heartbeat / freshness checks
                |
                v
[Alert state machine]
  Normal -> Watch -> Warning
  -> Operator verification
  -> Confirmed closure (human action)
                |
        +-------+--------+
        |                |
        v                v
[Operations dashboard] [Public / agency message]
        |
        v
[Road graph scenario engine]
  close confirmed edge(s)
  recalculate facility access
  compare baseline / detour
        |
        v
[Recovery workflow]
  inspection -> reopen approval
  -> event review -> threshold refinement
```

## 4. Field node design

### Sensor principle

A non-contact ultrasonic sensor is mounted above a known reference point, aimed at the water surface. It measures distance (d_t). A surveyed sensor reference elevation (z_s) gives a local water-level estimate:

[
h_t = z_s - d_t
]

This is only valid after installation geometry is surveyed, the sensor is mounted rigidly, the beam path is clear, and the reference datum is recorded. The sensor's blind zone, condensation, turbulence, insects, obstructions and mounting vibration must be tested. The level is a point observation, not a river discharge measurement.

### Node components
- Microcontroller with a low-power sleep/wake cycle.
- Waterproof ultrasonic probe suitable for outdoor ranging.
- Local timekeeping or trusted gateway timestamp.
- Power regulation and battery protection.
- Solar charging and battery storage where grid power is unavailable.
- Weather-resistant enclosure, cable glands, mounting bracket and tamper-resistant pole.
- Optional radio module chosen only after local spectrum rules and link budget are checked.

The prototype bill of materials in [FEASIBILITY_STUDY.md](FEASIBILITY_STUDY.md) is a planning estimate from public retail listings, not a procurement quote.

### Sampling and quality control
Initial design assumption for a prototype: sample every 60 seconds, retain a short rolling window and transmit a filtered reading every 2–5 minutes. These intervals are configurable and require field power/radio testing.

Do not assign Normal, Watch or Warning until at least three valid samples are available in the rolling window. With fewer than three valid samples, or with a stale/invalid feed, the operational state is UNKNOWN. For each reading, store:
- node ID and sensor ID;
- observation timestamp and ingestion timestamp;
- measured distance and derived stage (only when surveyed reference elevation exists);
- raw sample count and filtered value;
- battery voltage / node health if supported;
- quality flags and communications status;
- firmware/configuration version.

Reject or quarantine readings that are outside sensor range, missing, non-finite, timestamp-invalid, physically implausible under a site-specific rate-of-change bound, or inconsistent with repeated samples. Never convert missing or stale data into a safe state.

## 5. Alert state machine

Thresholds are **site-specific configuration**, not universal values. A local road authority and hydrology/engineering reviewer must set them from surveyed road low points, safe passage criteria, historical observations and applicable standards.

| State | Trigger | System action | Authority |
|---|---|---|---|
| Normal | Valid readings below the watch threshold; feed fresh | Display normal status and last reading | System |
| Watch | Configured watch threshold exceeded in at least 3 of 5 valid samples | Highlight site; notify operator for review | System creates advisory |
| Warning | Configured warning threshold exceeded in at least 3 of 5 valid samples, or independently corroborated rapid rise | Escalate advisory; show affected links/facilities | Operator / authorised agency |
| Verification pending | Sensor alert or community report requires field check | Record evidence, reporter, timestamp and photo if available | Human reviewer |
| Confirmed closure | Authorised person confirms unsafe passage and selects affected link(s) | Apply closure to operational graph; publish approved notice | Road authority / designated operator |
| Reopening pending | Water receded but inspection not complete | Keep closure in effect; request inspection | Human reviewer |
| Reopened | Authorised inspection confirms safe passage | Restore link and record approval | Road authority / designated operator |
| Unknown / stale | No valid update within configured freshness window, sensor fault or communications loss | Show status as unknown; escalate maintenance check; do not infer safe | System + operator |

Use hysteresis: the clear threshold must be lower than the alert threshold, and a state should not oscillate with each small measurement fluctuation. The values and number of consecutive readings are prototype defaults only and must be calibrated before deployment.

## 6. Network impact and access continuity

When a closure is confirmed (or when a clearly labelled hypothetical scenario is selected), the analysis should:

1. Remove the affected road edge(s) from the routable graph.
2. Recalculate shortest paths from relevant origin points to essential facilities.
3. Report destinations that become unreachable separately from destinations that remain reachable with a detour.
4. Report distance/time changes only when the graph and speed assumptions support them.
5. Identify the facilities and communities that require a manual response plan.
6. Offer alternate-route suggestions for operator review, not automatic dispatch.

For the current Bhayli worked example, a mapped OSM ford was removed as a **hypothetical closure**. Ten healthcare destinations remained reachable, with shortest-route increases of approximately 109–275 m. This is a graph stress test, not a record of an actual flood or closure. The current candidate catchment analysis is highly sensitive to depression-conditioning choices and is not used as a calibrated hydrologic input.

### Current prototype implementation boundary

The current React application has two separate network-analysis paths and one separate synthetic monitoring demonstration.

- **Browser Network Analysis:** loads committed road, facility, terrain-flow exposure and population-cell datasets for the selected study area; constructs a directed road graph in the browser; supports screened road-link search and hypothetical single/multi-link removal; recalculates alternate routes, facility reachability/detours and population-weighted access where cell data is available; and presents a searchable/filterable facility matrix with intervention-ranking provenance. Schema-v4 JSON and facility-impact CSV exports preserve scenario assumptions and limitations.
- **Server reference scenarios:** the Operations panel checks the FastAPI scenario catalogue and, only after an explicit operator action, invokes the fixed Savar N5 or Bhayli ford endpoint. The backend independently rebuilds the directed graph from committed GeoJSON, recomputes baseline and post-closure routes in both directions, and returns graph diagnostics, facility-level impacts, route geometries and limitations. The returned facility matrix is searchable and exportable as CSV; the complete server response is exportable as JSON. These are fixed hypothetical reference cases, not arbitrary server-side link editing. API failures and missing inputs are shown explicitly; archived results are not substituted.
- **Synthetic monitoring demonstration:** implements manual test samples, minimum-sample alert classification, illustrative threshold controls, simulated stale-input and sensor-outage/UNKNOWN handling, operator acknowledgement and a demonstration field-check step. These controls do not feed either network-analysis path. There is no live sensor ingestion API or device connection, the field-check action is not a real inspection, and the event log is session-only.

Dynamic browser and fixed-scenario backend network recomputation are implemented and covered by tests. Authenticated sensor ingestion, persistent incident records, authority-approved closure/reopening integration and field deployment remain engineering implementation/validation work, not completed prototype capabilities.

## 7. Communications and failure handling

- **Primary link:** use the most reliable locally available link at the site (Wi-Fi/cellular where available).
- **Alternative link:** a point-to-point low-power radio may be used where cellular coverage is poor, subject to spectrum approval and a tested gateway location.
- **Store-and-forward:** buffer timestamped records locally during outages and upload when connectivity returns.
- **Heartbeat:** distinguish sensor failure, node power failure, radio failure and backend outage where possible.
- **Manual fallback:** phone/radio/community reporting and a paper/telephone contact tree remain available.
- **No false reassurance:** if a feed is stale or unavailable, show UNKNOWN, not NORMAL.

Do not assume a nominal LoRa range from a product listing or paper. Measure the actual link budget, antenna height, obstruction, interference, legal transmit power and packet delivery at the proposed site.

## 8. Human roles and inclusive communication

| Role | Responsibility |
|---|---|
| Sensor caretaker | Visual inspection, cleaning, mounting and basic fault reporting |
| Monitoring operator | Review feed quality and incoming alerts |
| Local road authority / authorised responder | Verify passability and approve closure/reopening |
| Health facility / emergency coordinator | Confirm access needs and communicate service continuity |
| Community focal point | Relay accessible, locally understood notices and feedback |
| System maintainer | Backups, software, credentials, audit logs and maintenance |

Warnings should use plain language, local languages, clear location names and a defined action. Provide more than one channel (dashboard plus SMS/voice/community relay where feasible). Do not rely on a smartphone-only interface for people who may not have connectivity, literacy or accessible devices.

## 9. Security and governance

- Unique device identity and per-device credentials; no shared default password.
- Authenticated, encrypted transport where the radio/network stack supports it.
- Signed or integrity-protected messages; replay and timestamp checks.
- Least-privilege operator roles and an audit trail for closure/reopen actions.
- No personal tracking; collect only the data needed for operations.
- Publish only authority-approved road-status messages.
- Define who owns the node, who pays connectivity, who maintains it and who is accountable for public alerts.

## 10. Validation plan before deployment

1. Bench-test sensor distance against a measured reference over the intended range.
2. Test repeated readings, rain splash, condensation, obstructions and temperature variation.
3. Compare sensor stage against a staff gauge/manual observation at multiple levels.
4. Test data loss, stale feed, power loss, incorrect timestamps and radio outage.
5. Conduct a surveyed installation and establish a common vertical datum.
6. Have the road authority define safe-passage/closure criteria.
7. Run tabletop exercises with operators and community representatives.
8. Measure alert latency, packet delivery, false-alert rate, missed-alert rate and uptime during a pilot.
9. Validate route alternatives with local road users and emergency-service representatives.

No performance target should be presented as achieved until a measured pilot exists.

## 11. Engineering references

- UNDRR / WMO / ITU / IFRC, Early Warnings for All: https://earlywarningsforall.org/site/early-warnings-all
- UNDRR, Words into Action: Multi-hazard early warning systems: https://www.undrr.org/words-into-action/guide-multi-hazard-early-warning
- WFEO 2027 Challenge 4: https://worldengineeringday.net/hackathon/2027-challenge-4/
- Bangladesh LoRa flood-monitoring research (2026, Procedia Computer Science): https://doi.org/10.1016/j.procs.2026.06.403 — use as evidence that this class of architecture has been studied, not as a performance claim for R-ACCESS.
- FLOODLINK, infrastructure-independent LoRa warning and emergency communication (IEEE, 2026): https://doi.org/10.1109/I-SMAC70384.2026.11747927 — reported prototype cost and test results belong to that separate study, not this project.
