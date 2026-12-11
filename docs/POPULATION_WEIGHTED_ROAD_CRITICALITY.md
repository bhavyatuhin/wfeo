# Population-weighted road criticality and healthcare-access resilience

## Purpose and scope

This analysis identifies road links whose hypothetical loss most increases modelled population-weighted travel time to the nearest mapped healthcare feature. Savar and Bhayli are analysed independently. The ranking is consequence-only: no probability of link failure, hazard likelihood or combined risk score is estimated. It is a network-access screening model, not a flood forecast, observed road-closure analysis, emergency-response time model, healthcare-capacity model or proof of community isolation.

The reproducible implementation is scripts/analyze_population_weighted_road_criticality.py. Its outputs are generated under data/processed/population_weighted_road_criticality_v2/.

## Inputs and provenance

For each study, the model reads:

- The committed complete-geometry OSM road GeoJSON acquired for a 2 km context buffer.
- The committed OSM healthcare-feature GeoJSON.
- The boundary-area-weighted WorldPop 100 m population-cell file, including the original node assignment and snap distance.
- The committed population-access metrics and OSM inventory metadata.

The JSON result records the relative input paths, byte counts and SHA-256 hashes, the OSM extract provenance, population source/year/total, metric CRS, graph inventory and analysis timestamp. Savar uses EPSG:32646; Bhayli uses EPSG:32643. Population weights remain clipped to each study boundary even though the graph includes roads in the surrounding buffer.

WorldPop cells are modelled population weights, not census counts or household locations. OSM healthcare features are mapped points/polygons, not a verified facility census. Pharmacies and other mapped healthcare-related features may be included; capacity, opening status, clinical capability, service quality and referral patterns are not represented.

## Directed road graph and speed assumptions

Each physical road feature retains a unique source identity. Geometry length is measured in the local projected metric CRS. Shared OSM node IDs are used only when all endpoint coordinate samples agree within 1 m; larger disagreement stops the analysis rather than joining questionable endpoints.

Direction rules follow explicit OSM one-way tags:

- yes / true / 1: source u to v only.
- -1: source v to u only.
- no / false / 0: both directions.
- An untagged roundabout/circular junction and untagged motorway/motorway_link are treated as forward one-way; an explicit oneway=no remains bidirectional.
- Non-empty oneway:conditional tags and reversible, alternating or unrecognised direction values are excluded from routing rather than guessed.
- The model is a motor-vehicle access proxy. Explicit motorcar, motor_vehicle, vehicle and access restrictions are applied from most-specific to broadest; restricted or unrecognised values are excluded unless a more-specific tag explicitly permits motor-vehicle access.

Numeric maxspeed values in km/h, mph and knots are converted to km/h. For multiple unconditional numeric values, the lowest converted limit is used. Conditional values containing an at-sign and symbolic values are not interpreted as numeric limits. Where no usable numeric limit exists, the model uses the documented road-class defaults in the script. Those defaults are assumptions, not observed traffic speeds or locally calibrated emergency-vehicle speeds. The model assumes motor-vehicle travel; it does not estimate walking, cycling or public-transport accessibility.

For each directed edge e, indicative free-flow time is:

t_e = length_e / (speed_e / 60)

This does not include congestion, junction delay, turn penalties, vehicle restrictions beyond available OSM direction tags, road condition, emergency priority or time-of-day effects.

## Baseline population-weighted healthcare access

Each committed WorldPop cell keeps its precomputed nearest-road-node assignment. Each mapped healthcare feature is snapped to its nearest node in the same directed graph. The facility-node snap distribution is reported; these snaps are not surveyed entrances.

A reverse multi-source shortest-path calculation from all unique healthcare nodes computes, for every routable demand node i, the minimum directed travel time T_i to any mapped healthcare feature. It respects one-way restrictions. Cells assigned to the same node are aggregated by their population weights for graph computation and retained individually in the baseline CSV.

Reported baseline metrics include:

- Modelled population weight on routable graph nodes and population weight whose assigned node is absent from the graph.
- Population with a directed route and its share of routable population weight.
- Population-weighted mean, median and P90 nearest-healthcare travel time among reachable demand only.
- Population within 5, 10, 15, 30 and 60 indicative free-flow minutes; the finer 5- and 10-minute bands help distinguish dense urban access where broader bands saturate.
- Population-weighted mean distance along the selected fastest-time route.
- Mapped healthcare feature count, unique snapped nodes and snap-distance diagnostics.

Existing population-access results report shortest network distance. Those distance values are preserved as a separate reference and are not conflated with the new travel-time model.

## Single-link disruption and criticality ranking

The candidate screen selects up to 120 physical road links that carry the largest modelled population on one deterministic baseline shortest-time path to the nearest mapped healthcare feature. Path load is a lower-bound assignment when equal-cost alternative paths exist; it is not observed traffic volume.

Each selected physical link is removed independently, including its directed arc or arcs. The model then recomputes nearest-healthcare travel times for all routable demand nodes. For each candidate it reports:

- Population newly without a directed route, relative to baseline.
- Population whose travel time increases by more than 1, 5 or 10 minutes.
- Population-weighted mean added travel time among demand that remains reachable in both states.
- Population-weighted mean added distance along the fastest-time route among comparable reachable demand, and population with more than 100 m of added route distance.
- Population coverage within 15, 30 and 60 minutes after the hypothetical link removal.
- Baseline path-load population and demand-node count.

The primary access-loss score is expressed in person-minutes:

S_e = sum_i p_i * max(0, T_i,e - T_i,base) + 60 * sum_i p_i * I(i becomes newly unreachable)

Here p_i is the WorldPop weight at demand node i, and the second term applies only to demand that had a baseline route and loses it in the scenario. The 60-minute unreachable penalty is a transparent ranking convention, not a measured delay. The resulting score is consequence-only criticality, not risk: it does not include the probability of a road link failing. The output also recalculates ranks with 30- and 120-minute penalties. Ranking ties are broken by newly unreachable population, population with over-five-minute added time, baseline path load and stable segment key.

Each link is tested independently. The results are not additive and must not be summed to represent simultaneous closures. The top-120 screen is not exhaustive across every road segment; a link outside the candidate set is not thereby shown to be unimportant.

## Alternative-route redundancy and dependence

Two distinct measures are retained and must not be conflated:

1. **Scenario failure tolerance** counts how often the screened, independently tested high-demand link removals cause a demand origin to become unreachable or add more than five indicative free-flow minutes. This is limited to the candidate disruption set.
2. **Directed edge-disjoint healthcare routes** uses NetworkX 3.6.1's Edmonds–Karp maximum-flow implementation on a directed capacity graph. Every distinct physical OSM road segment contributes one unit of cut capacity. Parallel physical segments remain separate units; a bidirectional segment is represented by reciprocal directed arcs with the same physical identity, so any directed cut counts that segment once. Explicit one-way restrictions remain directional. A super-sink connects each unique mapped healthcare graph node using a deliberately non-binding capacity greater than the total road-segment count. This is not a facility service-capacity assumption.

The flow calculation is capped at two. It distinguishes one route, exactly two routes when the residual graph proves the maximum flow is two, and at least three when an augmenting path remains after reaching the cap. It does not claim an exact route count above two. When an exact one- or two-edge minimum cut is found, the output records one minimum-cut witness. Other minimum cuts may exist; the witness is not an exhaustive list of every critical link or pair.

The flow model is topological edge connectivity, not traffic capacity or road throughput. Unit capacity means one physical road segment is treated as one independent failure unit; it does not estimate how many vehicles the road carries. Routes may share junction vertices, bridge structures, drainage crossings, hazards, or other common-mode failure points, so edge-disjoint does not mean vertex-disjoint or hazard-independent. Multiple mapped facilities snapped to one road node share that graph destination; they are not treated as separate access points.

Every baseline-reachable population demand graph node is tested, not just the top 100. WorldPop cells assigned to the same road node are aggregated for the flow calculation. The CSV records each tested node, its population weight, route count capped at two, whether a capped count of two is exactly two or at least three, minimum-cut witness (when exact), and nearest-healthcare baseline time. Origins co-located with a mapped healthcare node are reported separately and are not assigned a road-route count. Demand nodes that were already baseline-unreachable are excluded from the edge-connectivity denominator and reported with their population weight; this does not prove that a real community is isolated.

To connect route redundancy to link ranking without falsely attributing all one-route population to a single arbitrary minimum-cut witness, the model also calculates **single-route-origin baseline path load**. For each one-route origin, its WorldPop weight is added to every physical segment on its deterministic fastest baseline path. The resulting `{study}_population_single_route_path_load_by_link.csv` is a transparent path-exposure proxy: it does not assert that every listed segment is a unique cut. Exact population newly unreachable after each individually simulated candidate-link removal remains the link-specific disruption-dependence measure. Candidate disruptions are still a screened subset, not exhaustive.

The origin GeoJSON maps all tested baseline-reachable origins with only one edge-disjoint route. These results remain dependent on OSM completeness, motor-vehicle access tags, nearest-node snapping and the mapped healthcare inventory.

## Sensitivity and uncertainty

The analysis includes:

- Unreachable penalties of 30, 60 and 120 minutes, with top-ten ranking outputs.
- Road-class default speed factors of 0.8 and 1.2, holding explicit OSM maxspeed values fixed, with top-ten overlap against the base ranking.
- Population-cell nearest-road-node snap thresholds of 50, 100 and 250 m, reporting included population, reachable share and weighted mean travel time.
- Healthcare feature snap median, P90 and count over 100 m.
- Input hashes, graph direction counts, unknown-direction exclusions, component counts and maximum shared-node endpoint spread.

These tests do not remove all uncertainty. OSM data can be incomplete or stale; WorldPop is modelled; nearest-node snaps are proxies; facility capacity is unknown; default speeds are uncalibrated; and no field validation is implied.

## Redundancy-aware criticality priority score

The original access-loss person-minute score and its 30/60/120-minute unreachable penalties remain available as separate components. The decision rank additionally uses a non-compensatory 0–100 empirical percentile score:

`criticality_score = max(percentile(access_loss_person_minutes), percentile(newly_unreachable_population), percentile(single_route_origin_baseline_path_load_population), percentile(population_weighted_baseline_travel_time_min_on_link_path), percentile(baseline_path_load_population))`

The five component percentiles are computed within each study's screened candidate-link set. No additive weights are used: a link ranks highly if it is extreme on at least one transparent consequence/dependence component, and a weak value on another component cannot offset it. The component percentile columns and the original access-loss-only rank are retained in the road-link CSV. Sensitivity diagnostics report top-ten overlap with each component-only ranking. Scores are study-relative and must not be compared as absolute quantities between Savar and Bhayli.

This is a prioritisation index, not a failure probability, hazard-risk score, cost-benefit result or estimate of intervention benefit. The candidate-link screen remains bounded to the top demand-loaded baseline shortest-time paths; links outside it are not shown to be unimportant.

## Decision-use and intervention interpretation

The ranked link list is an intervention-screening aid, not a cost-benefit ranking. High access-loss links warrant field verification of the mapped road, junction, access points and alternate route. Where a link failure disconnects demand, assess whether a genuinely independent access connection is feasible. Where it creates large detours, assess maintenance, junction reliability and whether the mapped detour is suitable for the relevant users. No construction cost, engineering feasibility, drainage capacity or realised benefit is inferred.

The app presents a ranked list, critical-link map, map points for population origins with reduced tolerance to tested failures, baseline accessibility measures and one-click hypothetical link testing. CSV exports provide the ranked link impacts, population-origin redundancy diagnostics (including coordinates) and per-cell baseline access. GeoJSON exports provide the top critical links and up to 200 vulnerable demand origins. Machine-readable JSON retains provenance and source identities.

## Explicit limitations

- No flood observations, observed road closures, hydraulic states or road passability are generated or inferred.
- No flood depths, rainfall-to-inundation conversion, road damage or bridge/culvert capacity are modelled.
- A graph route does not prove physical passability or emergency response feasibility.
- Disconnected graph components and population weights outside the routable graph do not prove real communities are isolated.
- Mapped healthcare features are not a verified facility census and do not represent capacity or clinical suitability.
- WorldPop population weights are not census counts or individual travel demand.
- Road-class speed defaults are assumptions, not measured traffic or emergency-vehicle speeds.
- The candidate set is screened to the top demand-loaded baseline path links; results are not exhaustive and independent link impacts are non-additive.
- Recommendations are priorities for verification and feasibility assessment, not guaranteed intervention benefits.
