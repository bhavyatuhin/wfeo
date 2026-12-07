# R-ACCESS — Feasibility Study and Indicative Cost Model

**Version:** 0.1 · **Prepared:** 2026-12-07  
**Status:** desktop study and retail-price estimate only; no field procurement or deployment claimed  
**Reference deployment context:** Bhayli, Vadodara, India (primary worked case); Savar, Bangladesh (separate transferability case)

## 1. Feasibility conclusion

A small, human-supervised water-level monitoring and road-access continuity pilot is technically plausible using commercially available microcontrollers, non-contact sensors, a local communications link and a web dashboard. The proposed architecture is intentionally modular so that the communication method can be selected after site survey and national spectrum review.

The system is **not yet deployment-ready**. No site has been surveyed for mounting, water-level datum, road-safety thresholds, radio coverage, solar exposure, authority ownership or public-warning protocol. The digital prototype must therefore be presented as a proof-of-workflow, not as a commissioned early-warning service.

## 2. Indicative one-site prototype configuration

A minimum pilot topology is one roadside sensing node and one receiving gateway.

- One waterproof ultrasonic sensor and one microcontroller at the roadside.
- One radio at the node and a matching radio + microcontroller at the gateway.
- One solar/battery supply for the remote sensing node.
- Weather-resistant enclosures for node and gateway.
- A web dashboard that ingests timestamped readings, checks freshness/quality, asks for human verification and shows network-access consequences.

The 10 W panel and 12 V 7 Ah battery below are **illustrative catalogue items only**. They are not proven to be correctly sized. Final sizing requires measured sleep/active current, transmit duty cycle, local solar-resource data, autonomy requirement, battery chemistry and charge-controller compatibility.

## 3. Indicative bill of materials (India retail listings checked 2026-12-07)

| Item | Qty | Reference listing | Unit price (INR) | Extended (INR) | Notes |
|---|---:|---|---:|---:|---|
| ESP32 Wi-Fi/Bluetooth development board | 2 | AM Electronics, ESP32 38-pin board | 450.00 | 900.00 | One node + one gateway; development-grade |
| JSN-SR04T waterproof ultrasonic sensor | 1 | Horizocart | 899.00 | 899.00 | Non-contact range sensor; validate blind zone and outdoor accuracy |
| SX1278 LoRa radio module | 2 | Horizocart | 479.00 | 958.00 | One at each end; permitted frequency/power must be checked locally |
| 12 V 10 W solar panel | 1 | Indian Hobby Center | 899.00 | 899.00 | Illustrative; final wattage depends on measured energy budget |
| 10 A solar charge controller | 1 | Indian Hobby Center | 429.00 | 429.00 | Confirm battery chemistry and panel compatibility |
| 12 V 7 Ah sealed battery | 1 | Starcomp | 890.00 | 890.00 | Illustrative storage option; verify cycle-life and outdoor temperature |
| ABS IP65 enclosure, 122×125×75 mm | 2 | DNA Solutions | 370.52 | 741.04 | One per node/gateway; cable entry and condensation still require design |
| **Listed-price subtotal** | | | | **5,716.04** | Excludes shipping and unlisted parts |

### Planning allowance and excluded costs

For early budgeting only, add an **unquoted ancillary allowance of ₹1,500–₹3,000** for cable glands, mounting brackets, pole/clamps, wiring, connectors, fusing, DC regulation, prototyping board, fasteners and weatherproofing. This is an explicit planning allowance, not a vendor quote.

| Cost view | Indicative amount |
|---|---:|
| Listed-price hardware subtotal | ₹5,716 |
| Ancillary planning allowance | ₹1,500–₹3,000 |
| **Prototype hardware planning range** | **₹7,216–₹8,716** |

Not included: installation labour, site survey, pole/foundation civil works, shipping, taxes where not included in listed prices, gateway mains/backup supply, SIM/data subscription, authority integration, calibration equipment, travel, maintenance visits, replacement parts or any multi-site expansion. Obtain local written quotations before procurement. Do not present the planning range as a turnkey installed cost.

### Price sources (checked 2026-12-07)

- ESP32 38-pin development board, ₹450: https://amelectronics.in/shop/?filter_category=solar-panel%2Clora-module-iot-and-wireless-modules%2Clithium-ion%2Cespressif
- JSN-SR04T waterproof ultrasonic sensor, ₹899: https://www.horizocart.com/
- SX1278 LoRa RA-02 module, ₹479: https://www.horizocart.com/
- 12 V 10 W solar panel, ₹899: https://www.indianhobbycenter.com/products/12v-10w-solar-panel-345-x-305-x-19-mm
- 10 A solar charge controller, ₹429: https://www.indianhobbycenter.com/pages/battery-power-centre
- 12 V 7 Ah battery, ₹890: https://starcomp.in/product/zebronics-zeb-ub5127-12v-7ah-sealed-maintenance-free-lead-acid-battery/
- IP65 ABS enclosure, ₹370.52 incl. GST: https://www.dnatechindia.com/ip65-abs-enclosure-cabinet-electronic-circuit-mounting.html

Prices, stock, specifications, shipping and tax treatment may change. Listings are indicative market references, not endorsement of a vendor or proof of component suitability.

## 4. Technical feasibility

| Subsystem | Feasibility | Main dependency / validation |
|---|---|---|
| Water-level sensing | Feasible for a simple prototype | Surveyed reference datum, sensor mounting, blind zone, turbulence, condensation, calibration against a staff gauge |
| Embedded node | Feasible | Low-power firmware, watchdog, timestamp integrity, local buffering, battery protection |
| Solar power | Feasible but not yet sized | Measured energy consumption, local irradiance, shading, autonomy days, battery/charge compatibility |
| Communications | Feasible with multiple options | Local cellular/Wi-Fi coverage or approved radio band, link budget, antenna placement, packet-loss tests |
| Backend/dashboard | Feasible | Authenticated ingestion, quality/freshness state, audit trail, reliable hosting and backup |
| Network impact | Feasible as a scenario tool | Validated road topology, edge identity, closures approved by an authority, route checks |
| Public alerting | Feasible only with governance | Approved sender, local languages, communication channels, escalation and accountability |
| Field operation | Not yet established | Named owner, trained caretaker, inspection schedule, maintenance budget and authority agreement |

## 5. Power design — sizing must be measured

Use the following energy budget before selecting a battery or panel:

[
E_{day} = sum_i P_i \, t_i
]

where each operating mode has measured power (P_i) and daily duration (t_i). Include sensor warm-up, measurement bursts, radio transmit/receive, processor wake time, standby current and conversion losses.

A preliminary panel estimate can use:

[
P_{panel} \geq \frac{E_{day}}{H_{sun} \times \eta}
]

where (H_{sun}) is conservative peak-sun-hours and (eta) is the combined derating factor. Battery capacity must cover the chosen no-sun autonomy window without exceeding the selected chemistry's permitted depth of discharge. The project has not yet measured node current or selected an autonomy target, so no runtime or year-round reliability claim is made.

## 6. Maintenance and operating model

### Routine
- Daily remote heartbeat and data-freshness review by the monitoring operator.
- Weekly visual inspection during the pilot; clean sensor face/probe and inspect cable glands.
- Monthly physical inspection of mount, enclosure seal, antenna and solar panel.
- Periodic manual staff-gauge comparison and calibration log.
- Battery health and charging checks at a cadence set by the battery manufacturer and pilot observations.
- After each event: inspect, document, confirm safe operation and review thresholds/false alerts.

### Ownership
A road authority or designated local institution must own the road-status decision. A community focal point may relay warnings but must not be made solely responsible for engineering safety decisions. The project team can provide the software and maintenance training but cannot replace statutory authorities.

### Consumables and recurring costs
- Connectivity/SIM charges where cellular service is selected.
- Replacement battery at end of measured service life.
- Sensor, cable, enclosure seal and mounting repairs.
- Site visits and calibration labour.
- Hosting, domain and backup services if a managed platform is used.

These recurring costs are not priced yet and must be included in a real procurement proposal.

## 7. Affordability and sustainability

Affordability should be assessed per monitored site and per population/service catchment, not by the sensor electronics alone. The modular architecture permits:
- a mains-powered gateway shared across nearby nodes where feasible;
- solar power only at remote nodes that need it;
- store-and-forward during communications outages;
- locally replaceable modules rather than a proprietary end-to-end device;
- a paper/phone/community fallback when digital services fail.

The prototype should avoid unnecessary camera surveillance or personal tracking. Water level, node health, road status and event logs are sufficient for the initial use case.

## 8. Deployment sequence

1. Obtain written agreement from the road/municipal authority and identify the operator.
2. Survey the road low point, watercourse, sensor mount and safe access for maintenance.
3. Establish vertical datum and staff-gauge reference.
4. Confirm communications and local spectrum compliance.
5. Measure power consumption and size the panel, controller and battery.
6. Bench-test the sensor and data pipeline.
7. Install a supervised pilot at one approved site.
8. Compare sensor readings with manual observations through dry and wet conditions.
9. Run tabletop closure/reopening and access-continuity exercises.
10. Expand only after a documented pilot review.

## 9. Risks and mitigations

| Risk | Consequence | Mitigation |
|---|---|---|
| Ultrasonic returns affected by turbulence/obstruction | False or missing level readings | Rigid mounting, stilling arrangement if appropriate, repeated samples, manual staff-gauge comparison |
| Sensor datum is wrong | Incorrect absolute water level | Survey reference elevation; record datum and inspection |
| Power sizing inadequate | Outage during adverse weather | Measure duty-cycle load; conservative autonomy and battery checks |
| Radio/cellular unavailable | Delayed alert | Store-and-forward, alternate link and manual fallback |
| Sensor threshold treated as automatic closure | Unsafe decision | Human authority, verification and audit log |
| OSM road graph incomplete | Wrong detour recommendation | Field/authority validation; show route limitations |
| DEM proxy misread as flood evidence | False claims | Evidence classes and explicit disclaimers |
| No maintenance owner | System degrades after installation | Named institution, budget and service schedule before deployment |
| Alert not accessible to all users | Unequal protection | Local-language, multi-channel messages and community feedback |

## 10. Impact measurement framework

Do not claim lives saved or economic loss avoided from this desktop study. A pilot should measure:

- sensor uptime and valid-reading fraction;
- median and 95th-percentile alert delivery latency;
- packet delivery and stale-data duration;
- false-alert and missed-alert rates after independent field verification;
- time from first threshold crossing to human verification;
- time to issue an approved public/agency message;
- number of essential facilities with at least one verified accessible route under each scenario;
- detour distance/time change using validated road speeds;
- time from recession to inspected reopening;
- maintenance cost per site-year.

Impact claims should be reported with denominators, observation periods and uncertainty.

## 11. Transferability to Savar

Savar may benefit from the same architecture, but it must not inherit Bhayli's thresholds, costs, drainage assumptions or network results. A separate Savar survey, data-quality audit, authority workflow, communications test and cost refresh are required. The Bangladesh LoRa monitoring study (2026) provides relevant regional context for a low-power sensor/gateway design, but its reported performance and costs are not R-ACCESS results: https://doi.org/10.1016/j.procs.2026.06.403.

## 12. References

- WFEO Challenge 4 brief: https://worldengineeringday.net/hackathon/2027-challenge-4/
- UNDRR/WMO Early Warnings for All: https://earlywarningsforall.org/site/early-warnings-all
- UNDRR multi-hazard early warning guidance: https://www.undrr.org/words-into-action/guide-multi-hazard-early-warning
- Bangladesh LoRa flood-monitoring study (2026): https://doi.org/10.1016/j.procs.2026.06.403
- FLOODLINK (IEEE, 2026): https://doi.org/10.1109/I-SMAC70384.2026.11747927
