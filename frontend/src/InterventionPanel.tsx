import { useEffect, useMemo, useRef, useState } from 'react';
import L from 'leaflet';

const RAW = 'https://raw.githubusercontent.com/bhavyatuhin/wfeo/main/';
type RouteDistribution = {
  origin_node_counts: Record<string, number>;
  population_weight_by_route_class: Record<string, number>;
  single_route_population_weight: number;
  two_or_more_route_population_weight: number;
  exactly_two_route_population_weight: number;
  three_or_more_route_population_weight: number;
  co_located_healthcare_population_weight: number;
  no_directed_route_population_weight: number;
};
type Intervention = {
  scenario_id: string;
  intervention_type: string;
  cost_independent_priority_rank: number;
  pareto_priority_tier: number | null;
  benefit_status?: string;
  assumptions: Record<string, unknown>;
  benefits: {
    population_weight_benefiting_with_new_route_or_faster_access: number;
    population_weight_newly_reachable: number;
    change_in_reachable_population_weight: number;
    population_weight_with_improved_route_availability: number;
    population_weight_upgraded_from_one_to_two_or_more_routes: number;
    population_weighted_time_saved_person_minutes_comparable_reachable_origins: number;
    population_weighted_mean_time_reduction_min_among_comparable_improved_origins: number;
    population_weighted_p50_time_reduction_min_among_comparable_improved_origins: number | null;
    population_weighted_p90_time_reduction_min_among_comparable_improved_origins: number | null;
    reduction_in_top_link_disruption_access_loss_person_minutes: number;
    reduction_in_top_link_disruption_newly_unreachable_population: number;
    change_in_population_weighted_mean_travel_time_min: number | null;
  };
  baseline_access: {
    population_weighted_mean_travel_time_min_reachable_only: number | null;
    population_with_directed_healthcare_route: number;
    reachable_share_pct_of_graph_node_population: number | null;
  };
  intervention_access: {
    population_weighted_mean_travel_time_min_reachable_only: number | null;
    population_with_directed_healthcare_route: number;
    reachable_share_pct_of_graph_node_population: number | null;
  };
  baseline_route_distribution: RouteDistribution;
  intervention_route_distribution: RouteDistribution;
  screened_critical_links_tested: number;
  feasibility_status: string;
};
type Summary = {
  study_id: string;
  study_area: string;
  generated_utc: string;
  candidate_connector_count: number;
  intervention_count: number;
  baseline_access: Intervention['baseline_access'];
  baseline_route_distribution: RouteDistribution;
  interventions: Intervention[];
  ranking_method: { method: string; additive_weights: null; construction_costs: string; engineering_feasibility: string };
  limitations: string[];
};
type Feature = { type: string; geometry: unknown; properties: Record<string, unknown> };
type GeoJson = { type: 'FeatureCollection'; features: Feature[] };

function fmt(value: number | null | undefined, digits = 1) {
  return value === null || value === undefined || !Number.isFinite(value)
    ? '—'
    : value.toLocaleString(undefined, { maximumFractionDigits: digits, minimumFractionDigits: digits });
}
function safe(value: unknown) {
  return String(value ?? '').replace(/[&<>"']/g, (char) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  })[char] ?? char);
}
function displayType(value: string) {
  return value === 'hypothetical_bidirectional_connector'
    ? 'Proposed alternative connection'
    : 'Existing-link speed improvement';
}

export default function InterventionPanel({ studyId }: { studyId: 'savar' | 'bhayli' }) {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [priorities, setPriorities] = useState<GeoJson | null>(null);
  const [alternatives, setAlternatives] = useState<GeoJson | null>(null);
  const [origins, setOrigins] = useState<GeoJson | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const mapHost = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError('');
    setSummary(null);
    setPriorities(null);
    setAlternatives(null);
    setOrigins(null);
    const base = 'data/processed/healthcare_intervention_optimisation_v1/';
    Promise.all([
      fetch(RAW + base + studyId + '_intervention_summary.json'),
      fetch(RAW + base + studyId + '_intervention_priorities.geojson'),
      fetch(RAW + base + studyId + '_modelled_alternative_routes.geojson'),
      fetch(RAW + base + studyId + '_intervention_benefit_origins.geojson'),
    ]).then(async ([summaryResponse, priorityResponse, alternativeResponse, originResponse]) => {
      if (!summaryResponse.ok || !priorityResponse.ok || !alternativeResponse.ok || !originResponse.ok) {
        throw new Error('Intervention optimisation outputs are not yet available for this study.');
      }
      const [summaryData, priorityData, alternativeData, originData] = await Promise.all([
        summaryResponse.json(), priorityResponse.json(), alternativeResponse.json(), originResponse.json(),
      ]);
      if (!cancelled) {
        setSummary(summaryData as Summary);
        setPriorities(priorityData as GeoJson);
        setAlternatives(alternativeData as GeoJson);
        setOrigins(originData as GeoJson);
      }
    }).catch((reason: unknown) => {
      if (!cancelled) setError(reason instanceof Error ? reason.message : 'Unable to load intervention outputs.');
    }).finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [studyId]);

  useEffect(() => {
    if (!priorities || !alternatives || !origins || !mapHost.current) return;
    const map = L.map(mapHost.current, {
      scrollWheelZoom: false, zoomControl: true,
      zoomAnimation: false, fadeAnimation: false, markerZoomAnimation: false,
    });
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19, attribution: '&copy; OpenStreetMap contributors',
    }).addTo(map);
    const priorityLayer = L.geoJSON(priorities as never, {
      style: (feature) => {
        const kind = String(feature?.properties?.intervention_type ?? '');
        return kind.includes('connector')
          ? { color: '#7c3aed', weight: 5, opacity: 0.95, dashArray: '8 6' }
          : { color: '#15803d', weight: 5, opacity: 0.9 };
      },
      onEachFeature: (feature, layer) => {
        const p = feature.properties ?? {};
        layer.bindPopup(
          '<strong>' + safe(p.scenario_id) + '</strong>' +
          '<br>Type: ' + safe(p.intervention_type) +
          '<br>Hypothetical: ' + safe(p.hypothetical) +
          '<br>Length: ' + safe(fmt(Number(p.length_m), 0)) + ' m' +
          '<br>Population benefiting: ' + safe(fmt(Number(p.benefit_population_weight), 0)) +
          '<br><em>' + safe(p.note) + '</em>',
        );
      },
    }).addTo(map);
    const alternativeLayer = L.geoJSON(alternatives as never, {
      style: { color: '#2563eb', weight: 3, opacity: 0.85, dashArray: '4 5' },
      onEachFeature: (feature, layer) => {
        const p = feature.properties ?? {};
        layer.bindPopup(
          '<strong>Modelled alternative route</strong>' +
          '<br>Origin population weight: ' + safe(fmt(Number(p.population_weight), 0)) +
          '<br>Indicative route time: ' + safe(fmt(Number(p.route_time_min), 2)) + ' min' +
          '<br>Not an observed or field-verified route.',
        );
      },
    }).addTo(map);
    const benefitLayer = L.geoJSON(origins as never, {
      pointToLayer: (feature, latlng) => {
        const population = Number(feature?.properties?.population_weight ?? 0);
        return L.circleMarker(latlng, {
          radius: Math.max(3, Math.min(9, 3 + Math.sqrt(Math.max(0, population)) / 25)),
          color: '#0f766e', fillColor: '#14b8a6', fillOpacity: 0.72, weight: 1,
        });
      },
      onEachFeature: (feature, layer) => {
        const p = feature.properties ?? {};
        layer.bindPopup(
          '<strong>Intervention benefit origin</strong>' +
          '<br>Scenario: ' + safe(p.scenario_id) +
          '<br>Modelled population weight: ' + safe(fmt(Number(p.population_weight), 0)) +
          '<br>Baseline time: ' + safe(fmt(p.baseline_travel_time_min as number | null, 2)) + ' min' +
          '<br>Intervention time: ' + safe(fmt(p.intervention_travel_time_min as number | null, 2)) + ' min' +
          '<br>Route class: ' + safe(p.baseline_route_class) + ' → ' + safe(p.intervention_route_class),
        );
      },
    }).addTo(map);
    const bounds = L.featureGroup([priorityLayer, alternativeLayer, benefitLayer]).getBounds();
    if (bounds.isValid()) map.fitBounds(bounds.pad(0.12));
    else map.setView([0, 0], 2);
    return () => {
      map.stop();
      map.off();
      map.remove();
    };
  }, [priorities, alternatives, origins, studyId]);

  const ranked = useMemo(
    () => summary?.interventions.slice(0, 8) ?? [],
    [summary],
  );

  return (
    <section className="network-card intervention-panel" aria-label="Healthcare access intervention optimisation">
      <div className="network-card-title">
        <div><span>INTERVENTION OPTIMISATION</span><h3>Which modelled improvements deliver the greatest access benefit?</h3></div>
        <small>{summary ? summary.generated_utc?.slice(0, 10) ?? 'Reproducible scenarios' : 'Reproducible scenarios'}</small>
      </div>
      {loading && <p className="network-muted" role="status">Loading intervention comparisons…</p>}
      {error && <p className="network-error" role="alert">{error}</p>}
      {summary && <>
        <p className="network-muted">
          {summary.candidate_connector_count} short candidate connectors and {summary.intervention_count} independent interventions were screened for {summary.study_area}.
          Every connector and speed uplift is hypothetical. Pareto tiers use benefits only; no construction costs or engineering feasibility ratings are available.
        </p>
        <div className="network-kpis intervention-kpis">
          <div><span>BASELINE MEAN TRAVEL TIME</span><strong>{fmt(summary.baseline_access.population_weighted_mean_travel_time_min_reachable_only, 2)} min</strong><small>Reachable demand only</small></div>
          <div><span>BASELINE ONE-ROUTE POPULATION</span><strong>{fmt(summary.baseline_route_distribution.single_route_population_weight, 0)}</strong><small>Modelled population weight</small></div>
          <div><span>BASELINE TWO-OR-MORE ROUTES</span><strong>{fmt(summary.baseline_route_distribution.two_or_more_route_population_weight, 0)}</strong><small>Edge-disjoint route screen</small></div>
          <div><span>BASELINE THREE-OR-MORE ROUTES</span><strong>{fmt(summary.baseline_route_distribution.three_or_more_route_population_weight, 0)}</strong><small>Flow residual distinguishes ≥3</small></div>
        </div>
        <div className="criticality-downloads">
          <a href={RAW + 'data/processed/healthcare_intervention_optimisation_v1/' + studyId + '_intervention_scenarios.csv'} target="_blank" rel="noreferrer">Download ranked interventions CSV</a>
          <a href={RAW + 'data/processed/healthcare_intervention_optimisation_v1/' + studyId + '_intervention_origin_benefits.csv'} target="_blank" rel="noreferrer">Download origin-level benefits CSV</a>
          <a href={RAW + 'data/processed/healthcare_intervention_optimisation_v1/' + studyId + '_intervention_disruption_comparison.csv'} target="_blank" rel="noreferrer">Download disruption comparison CSV</a>
        </div>
        <div className="intervention-map-wrap">
          <div className="intervention-map-legend">
            <span><i className="intervention-connector" /> Hypothetical connector</span>
            <span><i className="intervention-upgrade" /> Existing-link speed improvement</span>
            <span><i className="intervention-alternative" /> Modelled alternative route</span>
            <span><i className="intervention-origin" /> Population origin benefiting</span>
          </div>
          <div ref={mapHost} className="criticality-map" aria-label="Map of hypothetical intervention priorities and modelled alternative routes" />
          <small className="network-muted">Connector lines are straight-line candidate geometries between existing mapped graph nodes. Alternative routes follow mapped road geometries where available and avoid the baseline fastest-path segments; all remain modelled, not field-verified.</small>
        </div>
        <div className="intervention-ranking">
          <div className="network-card-title"><div><span>COST-INDEPENDENT PRIORITY</span><h3>Intervention comparison</h3></div><small>Pareto front · no additive weights</small></div>
          {ranked.length === 0 && <p className="network-muted">No candidate intervention produced a measurable scenario under the current geographic screen. This does not establish that no feasible intervention exists.</p>}
          <p className="network-muted">* Reachable-only means can have different population denominators before and after. Comparable person-minutes saved uses only origins reachable in both states.</p>
          {ranked.map((item) => {
            const b = item.benefits;
            const delta = b.change_in_population_weighted_mean_travel_time_min;
            const after = item.intervention_route_distribution;
            return (
              <article className="intervention-row" key={item.scenario_id}>
                <div className="intervention-row-heading">
                  <b>#{item.cost_independent_priority_rank} · {displayType(item.intervention_type)}</b>
                  <span>{item.pareto_priority_tier === null ? 'No measurable benefit' : 'Pareto tier ' + item.pareto_priority_tier}</span>
                </div>
                <small className="intervention-scenario-id">{item.scenario_id}</small>
                <div className="intervention-stats">
                  <span>Reachable-only mean change* <b>{delta === null ? '—' : (delta <= 0 ? '−' : '+') + fmt(Math.abs(delta), 3) + ' min'}</b></span>
                  <span>Population benefiting <b>{fmt(b.population_weight_benefiting_with_new_route_or_faster_access, 0)}</b></span>
                <span>Newly reachable <b>{fmt(b.population_weight_newly_reachable, 0)}</b></span>
                <span>Change in reachable population <b>{fmt(b.change_in_reachable_population_weight, 0)}</b></span>
                <span>After mean travel time <b>{fmt(item.intervention_access.population_weighted_mean_travel_time_min_reachable_only, 3)} min</b></span>
                  <span>One-route population upgraded <b>{fmt(b.population_weight_upgraded_from_one_to_two_or_more_routes, 0)}</b></span>
                  <span>Comparable person-minutes saved <b>{fmt(b.population_weighted_time_saved_person_minutes_comparable_reachable_origins, 0)}</b></span>
                <span>Mean reduction among improved comparable origins <b>{fmt(b.population_weighted_mean_time_reduction_min_among_comparable_improved_origins, 3)} min</b></span>
                <span>P50 / P90 reduction among improved origins <b>{fmt(b.population_weighted_p50_time_reduction_min_among_comparable_improved_origins, 3)} / {fmt(b.population_weighted_p90_time_reduction_min_among_comparable_improved_origins, 3)} min</b></span>
                  <span>Stress-test access-loss reduction <b>{fmt(b.reduction_in_top_link_disruption_access_loss_person_minutes, 0)} person-min</b></span>
                  <span>Stress-test newly unreachable reduction <b>{fmt(b.reduction_in_top_link_disruption_newly_unreachable_population, 0)}</b></span>
                </div>
                <div className="intervention-route-classes">
                  <span>After: 1 route {fmt(after.single_route_population_weight, 0)}</span>
                  <span>Exactly 2 {fmt(after.exactly_two_route_population_weight, 0)}</span>
                  <span>3+ routes {fmt(after.three_or_more_route_population_weight, 0)}</span>
                  <span>No directed route {fmt(after.no_directed_route_population_weight, 0)}</span>
                </div>
                <details>
                  <summary>Scenario assumptions and limitations</summary>
                  <pre>{JSON.stringify(item.assumptions, null, 2)}</pre>
                  <p>{item.feasibility_status}</p>
                  <p>Stress test: {item.screened_critical_links_tested} highest-ranked baseline link failures, each tested independently. Impacts are non-additive.</p>
                </details>
              </article>
            );
          })}
        </div>
        <details className="details">
          <summary>Ranking method, sensitivity and limitations</summary>
          <p>{summary.ranking_method.method}</p>
          <p>{summary.ranking_method.construction_costs} {summary.ranking_method.engineering_feasibility}</p>
          <p>Population sensitivity: uniform ±10% scaling changes absolute person-weighted quantities linearly but leaves normalized weighted means and shares unchanged. This does not model spatial uncertainty in WorldPop allocation.</p>
          <ul>{summary.limitations.map((limitation) => <li key={limitation}>{limitation}</li>)}</ul>
        </details>
      </>}
    </section>
  );
}
