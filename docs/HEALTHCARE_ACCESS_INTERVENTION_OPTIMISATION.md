# Healthcare-access intervention optimisation v1

## Purpose

This milestone extends the versioned population-weighted healthcare-access and directed edge-disjoint redundancy analysis. It evaluates modelled intervention scenarios for Savar and Bhayli separately. It is not a road-design, engineering-feasibility, cost-benefit, traffic assignment or hazard-risk study.

The implementation is scripts/optimise_healthcare_access_interventions.py; generated files are written to data/processed/healthcare_intervention_optimisation_v1/. The workflow first regenerates and validates the v2 criticality baseline, then runs and validates this intervention analysis from those outputs and the committed source datasets.

## Baseline and provenance

For each study, the script reloads the same committed buffered OSM road network, mapped healthcare features and boundary-area-weighted WorldPop 100 m cells used by the v2 criticality model. It rebuilds the directed graph with the existing speed, access, endpoint-consistency and one-way rules. The v2 criticality summary and all-origin route CSV provide the baseline critical-link screen and route-class assignments. Input file paths, SHA-256 hashes, byte sizes, population source/year and graph inventory are retained.

Savar and Bhayli are not merged. The population values are WorldPop model weights, not verified resident counts. Healthcare destinations are OSM-mapped features, not a verified facility inventory or capacity model.

## Intervention classes

### Existing-link speed improvement

The script selects up to three high-ranked critical road segments whose travel speed comes from the road-class default rather than an explicit OSM maxspeed. It applies a 25% assumed speed uplift to each selected segment independently. Explicit OSM maxspeed values are held fixed. A 10%, 25% and 50% uplift sensitivity is reported for the same links.

This is an abstract operating-speed improvement scenario. It does not claim that resurfacing, widening, drainage, maintenance or traffic management will produce that uplift. The network topology and edge-disjoint route counts do not change under a speed-only scenario.

### Proposed alternative connector

The script screens pairs of already existing road-graph nodes. An origin is considered when it is either baseline-unreachable in the directed graph or has only one edge-disjoint route to mapped healthcare. Its potential anchor must be baseline-reachable and have at least two edge-disjoint routes (or be co-located with a mapped healthcare node). Candidate endpoints must be 15–200 m apart and must not already have a direct road edge in either direction.

At most two candidates per study are retained using a transparent screen: descending modelled population weight, then shorter straight-line distance and stable node IDs. Baseline route class is reported but is not given an arbitrary class multiplier; this avoids automatically treating a graph-disconnected origin as a verified isolation priority. This is a candidate-generation screen, not a proof that the selected locations are constructible or optimal.

The candidate is a separately identified straight-line connector between the two existing graph nodes. The nodes are not merged, and no existing OSM feature is modified. The base scenario assumes a hypothetical bidirectional connector with a 20 km/h free-flow speed. Sensitivity tests use 10, 20 and 30 km/h; the highest-ranked candidate is also tested as one-way from the vulnerable origin to the anchor. Candidate length thresholds of 100, 150 and 200 m are reported.

A candidate line can cross private land, buildings, waterways, protected areas or unsuitable terrain. No cadastral, right-of-way, bridge, culvert, drainage, slope, geotechnical, traffic, environmental, safety or engineering assessment is available here. It is therefore a modelled location for field investigation, not a proposed road alignment ready for construction.

## Before-and-after metrics

For each scenario, the script recomputes directed shortest travel times to the nearest mapped healthcare feature. It reports:

- Population weight with and without a directed route, and the reachable share of population assigned to graph nodes.
- Reachable-only population-weighted mean, median and P90 indicative free-flow travel time. The reachable-only denominator may change when an intervention makes previously unreachable origins reachable; differences between these means are descriptive, not a same-population treatment effect.
- Comparable person-minutes saved for origins with a route in both baseline and intervention.
- Population weight newly reachable after an intervention, kept separate from comparable travel-time savings.
- Population-origin distribution of travel-time changes and the number/weight of origins benefiting through a new route, faster access or improved route redundancy.
- Population weight whose edge-disjoint route class improves, including one-route origins upgraded to two-or-more routes.
- Post-intervention one-route, exactly-two-route and at-least-three-route population weights. Route counts are directed and use one topological capacity unit per physical road segment; the flow cap and residual reachability distinguish exactly two from at least three.
- A per-origin CSV with baseline/intervention time, route class, population weight and benefit indicators.

The baseline route count is imported from the validated v2 CSV. Numeric and boolean CSV fields are interpreted explicitly; route-count coercion does not rely on pandas' inferred dtype.

### Important denominator distinction

Population cells snapped to graph nodes form the accessibility denominator. Population weights not assigned to graph nodes remain separately reported and are not treated as served. Baseline demand nodes with no directed route are also reported separately. A graph-disconnected node is not evidence that a real community is isolated.

Newly reachable demand has no finite baseline travel time. It is therefore reported as newly reachable population and is not assigned an invented baseline time or included in comparable person-minute savings. Travel-time savings are calculated only for demand origins reachable in both states. Comparable person-minute savings are the same-origin comparison; this is the preferred measure of travel-time improvement when the reachable population changes.

## Disruption resilience comparison

For each intervention, the script re-tests the same five highest-ranked baseline critical links from the v2 model. Each link is removed independently from the baseline graph and from the intervention graph. The comparison reports, per link:

- Baseline and intervention population-weighted access-loss person-minutes, including the existing 60-minute penalty for newly unreachable demand.
- Baseline and intervention newly unreachable population weight.
- Reduction in the disruption consequence after the intervention.

The five link failures are a screened subset, not exhaustive. Their impacts are independent and non-additive; totals across them are a comparative sum of separate stress tests, not a simultaneous multi-closure forecast. The 60-minute penalty remains a ranking convention, not an observed delay.

## Priority method

Interventions are ranked using non-compensatory Pareto fronts across five benefit dimensions:

1. Newly reachable modelled population weight.
2. Population weight upgraded from one to at least two edge-disjoint healthcare routes.
3. Comparable reachable-origin person-minutes saved.
4. Reduction in access-loss person-minutes across the five tested critical-link failures.
5. Reduction in newly unreachable population across those failures.

An intervention is dominated when another intervention is at least as good on every benefit dimension and strictly better on at least one. Pareto tier 1 contains non-dominated scenarios with measurable benefit. Scenarios with zero benefit on all five screened dimensions are labelled no measurable benefit and ranked after measurable scenarios; they are not assigned a Pareto tier. Negative disruption-loss reductions are retained as adverse outcomes rather than clipped to zero, so access gains that worsen a tested failure scenario remain in a Pareto trade-off instead of being hidden. Within each tier, deterministic tie-breaks are lexicographic: newly reachable population, one-to-two-or-more route upgrades, reduction in disruption access-loss person-minutes, reduction in newly unreachable population, comparable person-minutes saved, then stable scenario ID. No additive weights or composite benefit score are used.

Construction cost, land cost, benefit-cost ratio, delivery time, social acceptability and engineering feasibility are not available. The output is a cost-independent benefit screen, not an investment recommendation. Pareto tiers are within-study and are not comparable as absolute construction value between Savar and Bhayli.

## Sensitivity and uncertainty

- Connector assumed speed: 10, 20 and 30 km/h.
- Connector direction: bidirectional base assumption and one-way origin-to-anchor sensitivity for the highest-ranked candidate.
- Candidate connector length thresholds: 100, 150 and 200 m.
- Existing-link assumed speed uplift: 10%, 25% and 50%; explicit OSM maxspeed remains fixed.
- Uniform WorldPop weight multipliers: 0.9, 1.0 and 1.1. Normalised weighted means and population shares are invariant to a uniform multiplier; absolute population-weighted quantities scale linearly. This is an arithmetic check, not a spatial uncertainty model.

The analysis does not quantify uncertainty in WorldPop spatial allocation, OSM completeness, facility service capacity, road condition, traffic speeds or candidate constructability. Those uncertainties require independent data.

## Outputs and application

Per study, the generated package includes:

- Per-study and cross-study JSON summaries.
- Ranked intervention-scenario CSV.
- Per-origin intervention-benefit CSV.
- Per-intervention, per-link disruption-comparison CSV.
- Intervention-priority GeoJSON, containing hypothetical connector lines and existing-link speed-improvement priorities.
- Modelled-alternative-route GeoJSON, containing up to 20 population-heaviest upgraded one-route origins per connector, with alternative mapped-road path geometries that avoid each origin's baseline fastest-path road segments. This is a visual sample, not an exhaustive route export.
- Intervention-benefit-origin GeoJSON, showing population origins whose route/time outcome improves.
- A Markdown research report.

The application presents before/after access and route-redundancy metrics, Pareto-ranked interventions, scenario assumptions, CSV downloads and a map of proposed connectors, existing-link improvements, alternative paths and benefiting population origins.

## Interpretation limits

- All intervention scenarios are hypothetical; none is an observed road, closure, completed upgrade or field-verified project.
- Straight-line connectors are not surveyed or engineered alignments and may be infeasible.
- Free-flow times are indicative network estimates, not observed journey or emergency-response times.
- Edge-disjoint paths are topological road-segment alternatives, not independent corridors against shared junctions, bridges, hazards, congestion or healthcare-facility failure.
- Mapped OSM healthcare features do not establish capacity, opening hours, clinical suitability or quality.
- WorldPop weights are modelled estimates, not census counts.
- The five-link disruption comparison is a limited screen and is non-additive.
- No construction costs, engineering feasibility ratings, land acquisition assumptions or realised benefits are invented.
