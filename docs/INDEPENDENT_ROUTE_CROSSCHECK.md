# Independent route-solver cross-check

## Purpose

The Savar N5 stress test's primary route calculation uses NetworkX. This audit independently rebuilds the directed arc list from the same projected OSM road features and uses SciPy's sparse Dijkstra implementation to recompute the route distances.

It compares four values for each healthcare feature: event-to-facility baseline, event-to-facility after the hypothetical segment removal, facility-to-event baseline, and facility-to-event after removal. With 95 mapped healthcare features, the expected comparison count is 380.

## Reproduce

From the repository root, after generating the versioned Savar N5 v4 result package:

\`\`\`bash
uv run --project backend python scripts/run_savar_n5_network_accessibility.py
uv run --project backend python scripts/audit_independent_route_crosscheck.py
\`\`\`

The audit writes JSON and row-level CSV under:

\`data/processed/savar/network_resilience/n5_event_accessibility_v4/independent_route_crosscheck/\`

The route comparison tolerance is 0.05 m absolute and 1e-6 relative. It also checks that the independently reconstructed directed-arc count, node count and removed-arc count agree with the primary analysis before comparing route distances.

## What a pass means

A pass means the independent sparse shortest-path solver reproduces the NetworkX distances and reachability statuses for the same road features, direction/access interpretation, event node, facility snap nodes and hypothetical single-segment removal.

## What a pass does not mean

This is computational cross-validation, not independent field validation. Both solvers use the same OSM snapshot and the same snapped nodes. It does not prove that roads exist or are passable, that the reported event occurred on the selected segment, that any facility is operating or accessible to the public, or that the scenario represents an actual closure. The results remain network-distance stress tests, not measured travel times.
