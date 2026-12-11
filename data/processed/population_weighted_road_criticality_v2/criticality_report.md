# Population-weighted road criticality and healthcare-access resilience v2

Modelled network screening. Each road-link disruption is hypothetical and evaluated independently. Rankings measure consequence and topological dependence, not failure probability or hazard risk. Edge-disjoint route counts are capped at two and represent physical road-segment connectivity, not traffic capacity.

## Savar, Dhaka, Bangladesh

- Routable modelled population weight: 362,679.9.
- Mapped OSM healthcare features: 98.
- Weighted mean nearest-healthcare travel time among reachable demand: 1.49 min.
- Directed-route population share: 99.98%.
- Individually tested high-demand links: 120.
- All baseline-reachable demand graph nodes tested for directed edge redundancy: 1501.
- One edge-disjoint healthcare route: 372 origins; 21.20% of tested population weight.
- Distinct links on deterministic fastest paths of one-route origins: 2231.
- Top redundancy-aware link: 23747531:5623758734:5627921336:8; score 100.0/100; access loss 51,892.9 person-minutes; one-route origin path-load population 9,443.7.

## Bhayli, Vadodara, India

- Routable modelled population weight: 73,123.5.
- Mapped OSM healthcare features: 88.
- Weighted mean nearest-healthcare travel time among reachable demand: 1.78 min.
- Directed-route population share: 99.62%.
- Individually tested high-demand links: 120.
- All baseline-reachable demand graph nodes tested for directed edge redundancy: 1297.
- One edge-disjoint healthcare route: 610 origins; 47.60% of tested population weight.
- Distinct links on deterministic fastest paths of one-route origins: 3056.
- Top redundancy-aware link: 918117101:8527105016:11841007739:13782; score 100.0/100; access loss 16,754.3 person-minutes; one-route origin path-load population 1,748.6.

## Limitations

Road-class speeds are assumptions; healthcare features are OSM-mapped, not verified service inventories; population weights are WorldPop estimates; snaps are nearest-node proxies; candidate failures are independent and non-additive; no observed flood or closure is inferred.
