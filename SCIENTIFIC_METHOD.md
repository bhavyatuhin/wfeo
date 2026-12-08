# Scientific method

Status: **partially implemented and under validation**. Terrain/hydrology screening, network-accessibility experiments and sensitivity outputs exist in the repository; read this alongside docs/RESEARCH_STATUS.md. Parameters
marked *assumption* are placeholders to be fixed, justified and tested in the stated phase.

## 1. Guiding principles

1. **Three kinds of flood information are never merged:** observed (sensor-detected, dated),
   susceptibility (terrain-derived tendency), simulated (our scenario rules). See `app/core/evidence.py`.
2. **Claims match evidence.** "SAR-detected inundation" is not "flooding"; a susceptibility index is not a
   prediction; a simulation result is conditional on its assumptions.
3. **Reproducible:** every result is regenerable from a git commit, a config file, and manifest-listed inputs.
4. **Uncertainty reported:** sensitivity analysis for each assumption that can change a conclusion.

## 2. Study area and coordinate handling

- Two independent project-defined circular candidate extents of approximately 14 km² are currently used: Savar, Bangladesh (centre 23.84713 N, 90.25718 E; EPSG:32646) and Bhayli, Vadodara, India (centre 22.29052 N, 73.12697 E; EPSG:32643). These are not official administrative boundaries and remain pending visual/geographic validation.
- Geometry is stored/exchanged in EPSG:4326 with [lon, lat] coordinate order. Area and distance calculations use the appropriate local projected CRS for each study area. Never apply Savar's EPSG:32646 CRS to Bhayli.
- The application validates polygon geometry and computes area after projection. Boundary validation must include visual inspection, coverage/context checks and documented justification before final claims.

## 3. Road network, connectivity and criticality (Phase 1, 4)

**Acquisition.** OSMnx drivable network for the polygon (plus a buffer so that routes leaving the polygon are not
artificially cut; buffer size is an *assumption* to be tested). Store as a directed multigraph with edge length
in metres (EPSG:32646) and the OSM tags used. Record OSMnx version, simplification and intersection-consolidation
parameters, and query timestamp.

**Edge travel time.** `t_e = length_e / v_e`. `v_e` from OSM `maxspeed` when present, otherwise a class default
(*assumption*, D-017, with sensitivity range). Free-flow only; no congestion.

**Connectivity metrics (baseline):** number of nodes/edges, total length, intersection density, share of nodes in
the largest strongly connected component, number of components, circuity.

**Criticality** (two complementary views, kept separate):
- *Topological:* travel-time-weighted edge betweenness centrality; bridges and articulation points on the
  undirected simplification.
- *Functional (preferred):* for each edge `e`, the loss in accessibility (section 6) when `e` alone is removed,
  `DeltaA_e = A(G) - A(G - e)`. The network is small, so exhaustive single-edge removal is feasible.
  Report both rankings and their rank correlation.

**Tests:** toy graphs with analytically known betweenness, bridges and shortest paths (SYNTHETIC, in `tests/`).

## 4. Study-area boundary effects

Accessibility near the boundary depends on facilities and roads outside it. Facilities within the buffer are
included; sensitivity to buffer size is reported.

## 5. Hazard layers (Phases 2-3), kept as separate layers

### 5.1 Observed: SAR-detected inundation (`observed_flood`)

- Input: Sentinel-1 acquisitions over the study area on specific dates, chosen only from the real acquisition
  catalogue (D-015).
- Method (to be finalised and cited in Phase 3): radiometric calibration; speckle filtering; change detection against a
  dry-season/pre-event reference and/or thresholding of VV/VH backscatter; exclusion of permanent water.
- Output: per-acquisition binary mask with date/time, polarisation, threshold and method.
- Stated limitations: urban under-detection, overpass timing, vegetation, wind; **non-detection does not mean dry**.
  Treat as a lower bound on inundation, and do not equate it with road closure.

### 5.2 Susceptibility: terrain index (`environmental_susceptibility`)

- Input: Copernicus DEM only (a surface model). Candidate indices: elevation relative to local minimum/drainage
  line (HAND-like), local depression depth, slope. The chosen index and its parameters are fixed in Phase 3.
- Output: a continuous index/classes. It is **not** an observation or a forecast.
- Evaluation against observed layer (5.1): confusion-matrix metrics at stated thresholds and threshold-free
  (e.g. ROC-AUC), with the caveats that observations are few, spatially autocorrelated, and biased low in urban areas.
  No statement of "accuracy" without these caveats.

### 5.3 Rainfall (context)

IMERG accumulations (e.g. 1 h, 6 h, 24 h, event total) around each observed-flood date. Because the grid (~0.1 deg)
is coarser than the study area, rainfall characterises **events**, not spatial patterns inside the area. With only a
handful of events, rainfall-flood relationships are described, not statistically generalised.

## 6. Accessibility and population impact (Phase 5)

- Origins: WorldPop cells (population `p_i`; modelled estimates, not a census). Destinations: facilities `F_s` of
  service type `s` (types fixed in D-016). Origins/facilities are snapped to the nearest graph node, with snap distance recorded.
- Travel time `T_i^s(G) = min over f in F_s of d_G(i, f)` (shortest path on `t_e`; unreachable = infinity).
- **Access share:** `A_s(G, tau) = sum_i p_i * 1[T_i^s(G) <= tau] / sum_i p_i`, with thresholds `tau` per service
  (*assumption*; e.g. defined with reference to published guidance, to be cited).
- **Impact of a disruption:** `DeltaA = A(G0) - A(Gd)`, population newly beyond threshold, population newly
  disconnected (`T = infinity`), and change in mean/90th-percentile travel time (population-weighted).
- Population allocation to origins is one source of uncertainty: sensitivity to cell aggregation and snapping.

**Tests:** hand-solvable graphs (e.g. a line with one facility) where `A`, isolation and travel-time changes are known.

## 7. Disruption simulation (Phase 4)

Every output is `simulated_disruption`: a set of closed edges produced by an explicit rule. Families:

| Scenario | Rule | Basis |
|---|---|---|
| S1 Observed replay | Close edges whose intersection with the SAR-detected extent of date `d` exceeds fraction `theta` | one `observed_flood` layer + rule |
| S2 Susceptibility threshold | Close edges where index >= `theta` (a range of thresholds) | `environmental_susceptibility` + rule |
| S3 Baselines | Random removal of the same number of edges (seeded, many draws); targeted removal by criticality rank | graph only |

Depth-dependent speed is now implemented as a separate minimum-travel-time analysis using the published Pregnolato et al. (2017) standing-water curve (see docs/DEPTH_DISRUPTION_MODEL.md). The curve is transferred, not locally calibrated. It is capped by the indicative road free-flow speed and screens selected links as impassable at 300 mm in the light-vehicle model. Flow velocity is explicitly not modelled; rainfall is not converted directly to depth. The current Savar and Bhayli event records do not contain matched, surveyed road-depth observations and therefore cannot calibrate the curve. The UI marks selected depths as scenario assumptions and exports model provenance. S3 shows whether hazard-informed scenarios differ from chance and from worst-case targeting.

**Current browser implementation (screening stage).** The Operations workspace now exposes a baseline plus three
progressive relative-exposure stress presets. Localized stress removes the highest-overlap quartile of links in
conditioning-stable flow corridors (falling back to the highest-overlap quartile overall if no stable candidates
exist); moderate stress removes all stable-flow intersections plus the highest-overlap quartile of
conditioning-sensitive intersections; high stress removes every uniquely matched candidate in either class.
The selection is based on mapped road/flow-corridor overlap lengths, not water depth. These quartile rules are
explicit software-test assumptions, not calibrated hydrologic thresholds. The UI and version-2 scenario export
record the preset, selection rule, candidate counts and hypothetical interpretation. Manual link selection remains
available. The next scientific step is to replace or calibrate these screening rules using validated observed
inundation or a defensible terrain/water-depth susceptibility surface; do not describe these presets as a hydraulic
simulation or forecast.
A road being in a susceptible or detected area is an *assumption* that it is impassable; this is stated wherever results appear.

## 8. Intervention optimisation (Phase 6)

- **Candidates:** a finite list of segment-level interventions (e.g. raising a segment, adding a culvert, adding a
  link), each with a cost, and an explicit assumed effect (e.g. the segment is not closed in scenarios where it
  otherwise would be). Effects are assumptions unless supported by cited evidence.
- **Costs:** each has a cited source or a flag `assumption` (D-018). No cost is presented as fact without a source.
- **Objective:** maximise expected population-weighted accessibility (or minimise expected population beyond `tau`)
  across the scenario set, subject to `sum of selected costs <= B`.
- **Solving:** exact (MILP or exhaustive for small sets) where feasible; greedy marginal-gain as comparison; report the
  gap and the solution's sensitivity to `B`, to scenario weights and to cost assumptions.
- **Tests:** small instances solvable by hand/brute force.

## 9. Validation and sensitivity (Phase 7)

| Question | Approach |
|---|---|
| Do SAR extents look sensible? | Visual checks against the acquisition, plus any independent reports found (cited) |
| Does susceptibility align with observation? | Section 5.2, with caveats |
| Are conclusions robust? | One-at-a-time and joint ranges for speeds, `theta`, `tau`, buffer, snapping, population variant, facility set |
| Is OSM good enough? | Screening of tag completeness; comparison of candidate areas |

## 10. Reproducibility

- `uv.lock` and `package-lock.json` pin dependencies; versions recorded in manifests.
- Run configuration in version-controlled files; each result stores git commit, config hash, input hashes, seeds.
- Random procedures take an explicit seed; results of seeded runs are regression-tested.
- Raw inputs are retrieved by scripts; Git holds code, configs, manifests, not data.

## 11. What this study will not claim

It does not forecast floods, model hydraulics or drainage, show that an intervention *will* work, represent traffic
congestion, or generalise beyond the study area without further evidence. Findings are conditional on the
data and assumptions listed here.


## 8. Current implementation caveats

- Terrain and drainage outputs are screening indicators based on 30 m surface elevation and D8 flow routing. They do not represent calibrated hydraulic flow, flood depth, culvert capacity or road passability.
- Conditioning sensitivity is material. Unlimited depression filling generated an extreme accumulation result in the Bhayli mosaic analysis; robust interpretation should emphasize cells persistent across bounded scenarios and retain the full sensitivity record.
- The Gujarat telemetry series is not accepted as design rainfall because of temporal/value quality concerns. The Bhayli IIT Madras IDF capture is regional context from a point several kilometres from the study centre; its baseline period and site transferability are unresolved.
- The mapped OSM ford and its road-network closure are a graph-based hypothetical scenario only. The detour result is conditional on the mapped network and does not establish an actual flood closure.
- No event-specific Sentinel-1/GFM observed flood extent is currently established; therefore no observed-flood validation of the terrain susceptibility outputs is claimed.
