# Healthcare-access intervention optimisation v1

All interventions are hypothetical model scenarios. Proposed connector lines are straight-line candidates between existing OSM graph nodes, not observed roads or engineering designs. No construction costs or feasibility ratings are invented.

## Savar, Dhaka, Bangladesh

- Baseline reachable population weight: 362,598.4; weighted mean travel time: 1.493 min.
- Baseline single-route population weight: 76,875.4; 2+ route population weight: 276,146.0.
- Candidate connectors: 2; tested interventions: 5.
- Priority 1 (Pareto tier 1): connector:5623765646:5623709182 — newly reachable 0.0; upgraded one-to-2+ route population 957.1; comparable person-minutes saved 0.0.
- Priority 2 (Pareto tier 1): speed-upgrade:586781595:5606229564:5606229563:4666 — newly reachable 0.0; upgraded one-to-2+ route population 0.0; comparable person-minutes saved 140.1.
- Priority 3 (Pareto tier 2): connector:12033755460:5619406372 — newly reachable 0.0; upgraded one-to-2+ route population 808.2; comparable person-minutes saved 0.0.
- Priority 4 (Pareto tier 2): speed-upgrade:586781595:5606229562:5606229561:4668 — newly reachable 0.0; upgraded one-to-2+ route population 0.0; comparable person-minutes saved 115.8.
- Priority 5 (Pareto tier 3): speed-upgrade:586781595:5606229563:5606229562:4667 — newly reachable 0.0; upgraded one-to-2+ route population 0.0; comparable person-minutes saved 88.3.

## Bhayli, Vadodara, India

- Baseline reachable population weight: 72,843.4; weighted mean travel time: 1.777 min.
- Baseline single-route population weight: 34,673.8; 2+ route population weight: 37,855.2.
- Candidate connectors: 2; tested interventions: 5.
- Priority 1 (Pareto tier 1): connector:8575676508:8523150193 — newly reachable 0.0; upgraded one-to-2+ route population 220.2; comparable person-minutes saved 0.0.
- Priority 2 (Pareto tier 1): connector:8577336954:8527105015 — newly reachable 0.0; upgraded one-to-2+ route population 185.9; comparable person-minutes saved 0.5.
- Priority 3 (Pareto tier 1): speed-upgrade:743162721:6956293019:3748758984:9186 — newly reachable 0.0; upgraded one-to-2+ route population 0.0; comparable person-minutes saved 12.7.
- Priority 4 (Pareto tier 1): speed-upgrade:918117101:8527105016:11841007739:13782 — newly reachable 0.0; upgraded one-to-2+ route population 0.0; comparable person-minutes saved 64.9.
- Priority 5 (Pareto tier 1): speed-upgrade:918117101:11841007739:8527105015:13783 — newly reachable 0.0; upgraded one-to-2+ route population 0.0; comparable person-minutes saved 82.4.

## Interpretation and limitations

Pareto tiers avoid additive score weights but do not measure affordability, constructability or social acceptability. Uniform ±10% population-weight scaling is an arithmetic check, not a spatial uncertainty model. Speed and connector assumptions are uncalibrated. Each link failure is simulated independently. Modelled route availability is not proof of physical passability, hazard independence or healthcare service capacity.
