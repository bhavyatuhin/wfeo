import { useEffect, useMemo, useRef, useState } from 'react';
import L from 'leaflet';
import InterventionPanel from './InterventionPanel';

const RAW = 'https://raw.githubusercontent.com/bhavyatuhin/wfeo/main/';
type Link = {
  criticality_rank: number; criticality_score_0_100: number; access_loss_only_rank: number;
  segment_key: string; frontend_edge_key: string; osm_way_id: string; name: string;
  highway: string; direction: string; length_m: number; baseline_path_load_population: number;
  population_newly_unreachable: number; population_with_added_time_over_5_min: number;
  population_within_10_min: number;
  population_weighted_mean_added_time_min_reachable_comparable: number | null;
  population_weighted_mean_added_fastest_route_distance_m_reachable_comparable: number | null;
  access_loss_population_minutes_penalty_60: number;
  population_weighted_baseline_travel_time_min_on_link_path: number;
  single_route_origin_baseline_path_load_population: number;
  single_route_origin_nodes_on_baseline_path: number;
  rank_penalty_30: number;
  rank_penalty_120: number; recommendation: string;
};
type Summary = {
  study_id: string; study_area: string; generated_utc: string;
  demand: { population_weight_on_routable_nodes: number; population_weight_not_on_graph_nodes: number; population_source: string; population_year: number };
  healthcare: { mapped_osm_healthcare_features: number; unique_snapped_healthcare_nodes: number; facility_snap_median_m: number; facility_snap_p90_m: number; facility_snap_over_100m: number };
  baseline_access: {
    population_weighted_mean_travel_time_min_reachable_only: number | null;
    reachable_population_share_pct: number | null; population_within_5_min: number;
    population_within_10_min: number; population_within_15_min: number;
    population_within_30_min: number; population_within_60_min: number;
    population_with_nearest_healthcare_route: number;
  };
  single_link_disruption_method: { evaluated_candidate_count: number; candidate_screen: string; ranking: string; independent_scenarios_non_additive: boolean };
  edge_disjoint_redundancy: {
    method: string;
    population_origins_tested: number;
    population_origin_node_coverage: string;
    baseline_unreachable_population_origin_nodes_excluded: number;
    baseline_unreachable_population_weight_excluded: number;
    single_edge_disjoint_route_origins: number;
    two_or_more_edge_disjoint_route_origins: number;
    exactly_two_edge_disjoint_route_origins: number;
    at_least_three_edge_disjoint_route_origins: number;
    co_located_with_healthcare_origins: number;
    population_weight_tested: number;
    population_weight_with_only_one_edge_disjoint_route: number;
    population_weight_single_route_share_pct_of_tested: number | null;
    population_weight_with_two_or_more_edge_disjoint_routes: number;
    population_weight_co_located_with_healthcare_node: number;
    origins_with_exact_one_or_two_edge_minimum_cut_witness: number;
    single_route_origin_path_load_segment_count: number;
    interpretation: string;
  };
  redundancy_aware_criticality_score: {
    method: string; scale: string; weights: string; components: string[];
    top_10_overlap_with_access_loss_only: number;
    top_10_overlap_with_single_route_origin_path_load_only: number;
    top_10_overlap_with_newly_unreachable_only: number;
    top_10_overlap_with_baseline_accessibility_only: number;
    top_10_overlap_with_baseline_path_load_only: number;
  };
  sensitivity: {
    road_class_default_speed_factors: Array<{ default_speed_factor: number; top_10_overlap_with_base: number }>;
    unreachable_penalty_top_10_segment_keys: Record<string, string[]>;
  };
  critical_links: Link[];
  limitations: string[];
  provenance: { source_files: Record<string, { path: string; sha256: string }> };
};
type GeoJson = { type: 'FeatureCollection'; features: Array<{ type: string; geometry: unknown; properties: Record<string, unknown> }> };

function fmt(value: number | null | undefined, digits = 1) {
  return value === null || value === undefined || !Number.isFinite(value) ? '—' : value.toLocaleString(undefined, { maximumFractionDigits: digits, minimumFractionDigits: digits });
}
function escapeHtml(value: unknown) {
  return String(value ?? '').replace(/[&<>"']/g, (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char] ?? char);
}

export default function CriticalityPanel({ studyId, onSelectLink }: { studyId: 'savar' | 'bhayli'; onSelectLink: (key: string) => void }) {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [geojson, setGeojson] = useState<GeoJson | null>(null);
  const [redundancyGeojson, setRedundancyGeojson] = useState<GeoJson | null>(null);
  const [edgeRedundancyGeojson, setEdgeRedundancyGeojson] = useState<GeoJson | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const mapHost = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true); setError(''); setSummary(null); setGeojson(null); setRedundancyGeojson(null); setEdgeRedundancyGeojson(null);
    const base = 'data/processed/population_weighted_road_criticality_v2/';
    Promise.all([
      fetch(RAW + base + studyId + '_criticality_summary.json'),
      fetch(RAW + base + studyId + '_critical_links.geojson'),
      fetch(RAW + base + studyId + '_population_redundancy.geojson'),
      fetch(RAW + base + studyId + '_population_edge_redundancy.geojson'),
    ]).then(async ([summaryResponse, mapResponse, redundancyResponse, edgeRedundancyResponse]) => {
      if (!summaryResponse.ok || !mapResponse.ok || !redundancyResponse.ok || !edgeRedundancyResponse.ok) throw new Error('Reproducible criticality outputs are not available for this study yet.');
      const [summaryData, mapData, redundancyData, edgeRedundancyData] = await Promise.all([
        summaryResponse.json(), mapResponse.json(), redundancyResponse.json(), edgeRedundancyResponse.json(),
      ]);
      if (!cancelled) {
        setSummary(summaryData as Summary);
        setGeojson(mapData as GeoJson);
        setRedundancyGeojson(redundancyData as GeoJson);
        setEdgeRedundancyGeojson(edgeRedundancyData as GeoJson);
      }
    }).catch((reason: unknown) => {
      if (!cancelled) setError(reason instanceof Error ? reason.message : 'Unable to load criticality outputs.');
    }).finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [studyId]);

  useEffect(() => {
    if (!geojson || !redundancyGeojson || !edgeRedundancyGeojson || !mapHost.current) return;
    const map = L.map(mapHost.current, { scrollWheelZoom: false, zoomControl: true });
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19, attribution: '&copy; OpenStreetMap contributors',
    }).addTo(map);
    const links = L.geoJSON(geojson as never, {
      style: (feature) => {
        const rank = Number(feature?.properties?.criticality_rank ?? 999);
        return { color: rank <= 10 ? '#c2413b' : rank <= 30 ? '#d68a32' : '#d3b34a', weight: rank <= 10 ? 6 : rank <= 30 ? 4 : 3, opacity: 0.9 };
      },
      onEachFeature: (feature, layer) => {
        const p = feature.properties ?? {};
        layer.bindPopup(
          '<strong>Rank ' + escapeHtml(p.criticality_rank) + ': ' + escapeHtml(p.name || 'Unnamed road') + '</strong>' +
          '<br>OSM way ' + escapeHtml(p.osm_way_id) +
          '<br>Population on baseline route: ' + escapeHtml(fmt(Number(p.baseline_path_load_population), 0)) +
          '<br>Newly unreachable: ' + escapeHtml(fmt(Number(p.population_newly_unreachable), 0)) +
          '<br>Added person-minutes: ' + escapeHtml(fmt(Number(p.access_loss_population_minutes_penalty_60), 0)),
        );
      },
    }).addTo(map);
    const vulnerableOrigins = L.geoJSON(redundancyGeojson as never, {
      pointToLayer: (feature, latlng) => {
        const tolerance = Number(feature?.properties?.tested_failure_tolerance_share_pct ?? 100);
        const population = Number(feature?.properties?.population_weight ?? 0);
        const color = tolerance <= 50 ? '#b42318' : tolerance <= 80 ? '#d97706' : '#b59a27';
        return L.circleMarker(latlng, {
          radius: Math.max(3, Math.min(8, 3 + Math.sqrt(Math.max(0, population)) / 30)),
          color, fillColor: color, fillOpacity: 0.72, weight: 1,
        });
      },
      onEachFeature: (feature, layer) => {
        const p = feature.properties ?? {};
        layer.bindPopup(
          '<strong>Population origin with low tested-failure tolerance</strong>' +
          '<br>Modelled population weight: ' + escapeHtml(fmt(Number(p.population_weight), 0)) +
          '<br>Tested link failures: ' + escapeHtml(p.tested_candidate_disruptions) +
          '<br>Failures causing disconnection: ' + escapeHtml(p.candidate_failures_causing_unreachable) +
          '<br>Failures adding over 5 min: ' + escapeHtml(p.candidate_failures_causing_over_5min_detour) +
          '<br>Tolerance share: ' + escapeHtml(fmt(Number(p.tested_failure_tolerance_share_pct))) + '%',
        );
      },
    }).addTo(map);
    const singleRouteOrigins = L.geoJSON(edgeRedundancyGeojson as never, {
      pointToLayer: (feature, latlng) => {
        const population = Number(feature?.properties?.population_weight ?? 0);
        return L.circleMarker(latlng, {
          radius: Math.max(3, Math.min(8, 3 + Math.sqrt(Math.max(0, population)) / 30)),
          color: '#6846b5', fillColor: '#8b70d0', fillOpacity: 0.78, weight: 1.5,
        });
      },
      onEachFeature: (feature, layer) => {
        const p = feature.properties ?? {};
        layer.bindPopup(
          '<strong>Only one edge-disjoint directed route to mapped healthcare</strong>' +
          '<br>Modelled population weight: ' + escapeHtml(fmt(Number(p.population_weight), 0)) +
          '<br>Nearest-care travel time: ' + escapeHtml(fmt(Number(p.nearest_healthcare_travel_time_min), 2)) + ' min' +
          '<br>Edge-disjoint route count (capped at 2): ' + escapeHtml(p.edge_disjoint_paths_capped_at_2) +
          '<br>One minimum-cut witness (not exhaustive): ' + escapeHtml(
            Array.isArray(p.minimum_cut_witness_segment_keys)
              ? p.minimum_cut_witness_segment_keys.join(', ')
              : 'not identified at the two-route cap'
          ),
        );
      },
    }).addTo(map);
    const bounds = L.featureGroup([links, vulnerableOrigins, singleRouteOrigins]).getBounds();
    if (bounds.isValid()) map.fitBounds(bounds.pad(0.12));
    else map.setView(studyId === 'savar' ? [23.84713, 90.25718] : [22.29052, 73.12697], 13);
    return () => { map.remove(); };
  }, [geojson, redundancyGeojson, edgeRedundancyGeojson, studyId]);

  const topLinks = useMemo(() => summary?.critical_links.slice(0, 10) ?? [], [summary]);
  const maxScore = Math.max(1, ...topLinks.map((link) => link.access_loss_population_minutes_penalty_60));

  return (
    <article className="network-card criticality-panel" aria-label="Population-weighted road criticality">
      <div className="network-card-title">
        <div><span>POPULATION-WEIGHTED ROAD CRITICALITY</span><h3>Which links matter most for healthcare access?</h3></div>
        <small>{summary ? summary.generated_utc.slice(0, 10) : 'Reproducible analysis'}</small>
      </div>
      {loading && <p className="network-muted" role="status">Loading population-weighted criticality results…</p>}
      {error && <p className="network-error" role="alert">{error}</p>}
      {summary && <>
        <p className="network-muted">WorldPop {summary.demand.population_year} demand weights · {summary.healthcare.mapped_osm_healthcare_features} OSM healthcare features · {summary.single_link_disruption_method.evaluated_candidate_count} individually simulated high-demand links. Criticality uses a non-compensatory maximum component-percentile score with no additive weights; it is not a failure-probability or hazard-risk estimate. Each link is removed independently; impacts are not additive.</p>
        <div className="network-kpis criticality-kpis">
          <div><span>MEAN NEAREST-CARE TRAVEL TIME</span><strong>{fmt(summary.baseline_access.population_weighted_mean_travel_time_min_reachable_only)} min</strong><small>Reachable population only</small></div>
          <div><span>POPULATION WITH A DIRECTED ROUTE</span><strong>{fmt(summary.baseline_access.reachable_population_share_pct)}%</strong><small>{fmt(summary.baseline_access.population_with_nearest_healthcare_route, 0)} modelled people</small></div>
          <div><span>WITHIN 10 MINUTES</span><strong>{fmt(summary.baseline_access.population_within_10_min, 0)}</strong><small>Indicative free-flow assumptions</small></div>
          <div><span>HEALTHCARE FEATURES</span><strong>{summary.healthcare.mapped_osm_healthcare_features}</strong><small>{summary.healthcare.unique_snapped_healthcare_nodes} unique snapped nodes</small></div>
        </div>
        <p className="network-muted">Coverage percentages use the population weight assigned to graph nodes as their denominator ({fmt(summary.demand.population_weight_on_routable_nodes, 0)}). Population weight without a matching graph node ({fmt(summary.demand.population_weight_not_on_graph_nodes, 0)}) is reported separately and is not treated as safely served. The 15/30/60-minute bands are screening thresholds, not official service standards.</p>
        <div className="criticality-downloads">
          <a href={RAW + 'data/processed/population_weighted_road_criticality_v2/' + studyId + '_road_link_criticality.csv'} target="_blank" rel="noreferrer">Download ranked road-link CSV</a>
          <a href={RAW + 'data/processed/population_weighted_road_criticality_v2/' + studyId + '_population_redundancy.csv'} target="_blank" rel="noreferrer">Download population redundancy CSV</a>
          <a href={RAW + 'data/processed/population_weighted_road_criticality_v2/' + studyId + '_population_redundancy.geojson'} target="_blank" rel="noreferrer">Download scenario redundancy GeoJSON</a>
          <a href={RAW + 'data/processed/population_weighted_road_criticality_v2/' + studyId + '_population_edge_redundancy.csv'} target="_blank" rel="noreferrer">Download edge-disjoint route CSV</a>
          <a href={RAW + 'data/processed/population_weighted_road_criticality_v2/' + studyId + '_population_edge_redundancy.geojson'} target="_blank" rel="noreferrer">Download single-route origin GeoJSON</a>
          <a href={RAW + 'data/processed/population_weighted_road_criticality_v2/' + studyId + '_population_single_route_path_load_by_link.csv'} target="_blank" rel="noreferrer">Download one-route origin path-load CSV</a>
          <a href={RAW + 'data/processed/population_weighted_road_criticality_v2/' + studyId + '_population_access_baseline.csv'} target="_blank" rel="noreferrer">Download population access baseline CSV</a>
        </div>
        <div className="criticality-map-wrap">
          <div className="criticality-map-legend"><span><i className="criticality-rank-1" /> Rank 1–10 links</span><span><i className="criticality-rank-2" /> Rank 11–30 links</span><span><i className="criticality-rank-3" /> Rank 31–100 links</span><span><i className="criticality-origin" /> Scenario-vulnerable origins</span><span><i className="criticality-single-route" /> Only one edge-disjoint healthcare route</span></div>
          <div ref={mapHost} className="criticality-map" aria-label="Map of population-weighted critical road links" />
          <small className="network-muted">Top 100 screened links, scenario-vulnerable origins and all baseline-reachable demand nodes with only one edge-disjoint directed healthcare route. Point popups show one exact minimum-cut witness when available; alternative minimum cuts may also exist.</small>
        </div>
        <div className="criticality-ranking">
          <div className="network-card-title"><div><span>INTERVENTION SCREENING</span><h3>Top ten redundancy-aware criticality priorities</h3></div><small>Maximum component percentile · no weights</small></div>
          {topLinks.map((link) => (
            <div className="criticality-row" key={link.segment_key}>
              <div className="criticality-row-main">
                <b>#{link.criticality_rank} · {link.name || 'Unnamed road'} <small>OSM {link.osm_way_id} · {link.highway} · {fmt(link.length_m, 0)} m</small></b>
                <span>Score {fmt(link.criticality_score_0_100, 1)} / 100 · {fmt(link.access_loss_population_minutes_penalty_60, 0)} person-min</span>
              </div>
              <div className="criticality-bar"><i style={{ width: String(100 * link.criticality_score_0_100 / maxScore) + '%' }} /></div>
              <div className="criticality-row-stats">
                <small>{fmt(link.baseline_path_load_population, 0)} population on baseline route</small>
                <small>Mean baseline nearest-care time on this link's assigned paths: {fmt(link.population_weighted_baseline_travel_time_min_on_link_path, 2)} min</small>
                <small>{fmt(link.population_newly_unreachable, 0)} newly unreachable</small>
                <small>{fmt(link.population_with_added_time_over_5_min, 0)} with +5 min</small>
                <small>Mean detour: {fmt(link.population_weighted_mean_added_time_min_reachable_comparable, 2)} min</small>
                <small>Mean added distance: {fmt(link.population_weighted_mean_added_fastest_route_distance_m_reachable_comparable, 0)} m</small>
                <small>{fmt(link.single_route_origin_baseline_path_load_population, 0)} one-route origin population on this baseline path</small>
                 <small>{fmt(link.single_route_origin_nodes_on_baseline_path, 0)} one-route origin nodes on this path</small>
                 <small>{fmt(link.population_within_10_min, 0)} within 10 min after failure</small>
                <small>Penalty ranks {link.rank_penalty_30}/{link.rank_penalty_120} (30/120 min)</small>
              </div>
              <p>{link.recommendation}</p>
              <button type="button" onClick={() => onSelectLink(link.frontend_edge_key)}>Test this link in the active scenario</button>
            </div>
          ))}
        </div>
        <InterventionPanel studyId={studyId} />
        <details className="details">
          <summary>Method, redundancy, sensitivity and limitations</summary>
          <p>{summary.single_link_disruption_method.candidate_screen}</p>
          <p>{summary.single_link_disruption_method.ranking}</p>
          <p>Exact directed edge-disjoint route screen: {summary.edge_disjoint_redundancy.population_origins_tested} of all baseline-reachable population-origin graph nodes; {summary.edge_disjoint_redundancy.single_edge_disjoint_route_origins} have only one independent physical-road-edge route to mapped healthcare ({fmt(summary.edge_disjoint_redundancy.population_weight_single_route_share_pct_of_tested)}% of tested population weight), and {summary.edge_disjoint_redundancy.two_or_more_edge_disjoint_route_origins} have at least two ({summary.edge_disjoint_redundancy.exactly_two_edge_disjoint_route_origins} exactly two; {summary.edge_disjoint_redundancy.at_least_three_edge_disjoint_route_origins} at least three). {summary.edge_disjoint_redundancy.baseline_unreachable_population_origin_nodes_excluded} baseline-unreachable demand nodes ({fmt(summary.edge_disjoint_redundancy.baseline_unreachable_population_weight_excluded, 0)} population weight) are excluded from the redundancy denominator and reported separately. {summary.edge_disjoint_redundancy.interpretation}</p>
          <p>Redundancy-aware criticality score: {summary.redundancy_aware_criticality_score.method} Components are {summary.redundancy_aware_criticality_score.components.join(', ')}. {summary.redundancy_aware_criticality_score.weights} Top-ten overlap with access-loss-only ranking: {summary.redundancy_aware_criticality_score.top_10_overlap_with_access_loss_only}/10; with one-route baseline path-load-only: {summary.redundancy_aware_criticality_score.top_10_overlap_with_single_route_origin_path_load_only}/10; with newly-unreachable-only: {summary.redundancy_aware_criticality_score.top_10_overlap_with_newly_unreachable_only}/10; with baseline-accessibility-only: {summary.redundancy_aware_criticality_score.top_10_overlap_with_baseline_accessibility_only}/10; with baseline path-load-only: {summary.redundancy_aware_criticality_score.top_10_overlap_with_baseline_path_load_only}/10.</p>
          <p>Speed sensitivity: top-ten overlap under ±20% road-class default speeds was {summary.sensitivity.road_class_default_speed_factors.map((item) => String(item.top_10_overlap_with_base) + '/10').join(' and ')}. Explicit OSM speed limits were held fixed.</p>
          <p>Facility snap median/P90: {fmt(summary.healthcare.facility_snap_median_m)} / {fmt(summary.healthcare.facility_snap_p90_m)} m; {summary.healthcare.facility_snap_over_100m} mapped features exceed 100 m.</p>
          <ul>{summary.limitations.map((limitation) => <li key={limitation}>{limitation}</li>)}</ul>
          <p>Source hashes: {Object.entries(summary.provenance.source_files).map(([name, source]) => name + ': ' + source.sha256.slice(0, 12)).join(' · ')}</p>
        </details>
      </>}
    </article>
  );
}
