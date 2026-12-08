import { useEffect, useMemo, useRef, useState } from 'react';
import L from 'leaflet';
import { buildFacilityImpactCsv, buildScenarioJson, type FacilityImpactExportRow, type ScenarioExport } from './ScenarioExport';

type Point = [number, number];
type Feature = { type: string; properties: Record<string, unknown>; geometry: { type: string; coordinates: any } };
type Collection = { type: string; features: Feature[] };
export type Edge = { id: string; key: string; u: string; v: string; length: number; coords: Point[]; highway: string; name: string; speed: number; oneway: boolean };
type Facility = { id: string; name: string; category: string; point: Point; node: string; snapMetres: number };
type Candidate = { key: string; label: string; exposure: number; highway: string; stable: boolean };
type Route = { distance: number; minutes: number; nodes: string[]; edges: Edge[] } | null;
type Props = { studyId: 'savar' | 'bhayli'; studyName: string };
type PopulationMetrics = {
  population_year: number;
  population_source: string;
  population_estimate_exact_boundary: number;
  population_with_baseline_route: number;
  population_with_closure_route: number;
  population_newly_unreachable_under_hypothetical_closure: number;
  baseline_unreachable_population: number;
  population_with_longer_nearest_healthcare_route: number;
  population_weighted_mean_nearest_healthcare_distance_baseline_m: number;
  population_weighted_mean_nearest_healthcare_distance_closure_m: number;
  population_weighted_mean_detour_m: number;
  population_weighted_p90_nearest_road_snap_m: number;
  maximum_population_cell_snap_distance_m: number;
  closure_way_id: string;
  closure_segment_length_m?: number;
  interpretation: string;
  limitations: string[];
};

const RAW = 'https://raw.githubusercontent.com/bhavyatuhin/wfeo/main/';
const SOURCES = {
  savar: {
    roads: 'data/processed/transport_network/savar_roads_enriched.geojson',
    facilities: 'data/processed/essential_facilities/savar_healthcare_facilities_enriched.geojson',
    stable: 'data/processed/savar/hydrology_robustness/transport_evidence/roads_stable_10ha.geojson',
    sensitive: 'data/processed/savar/hydrology_robustness/transport_evidence/roads_sensitive_10ha.geojson',
    priority: 'data/processed/savar/network_resilience/route_criticality_candidates.json',
    population: 'data/processed/savar/engineering/population_weighted_access_v1/population_access_metrics.json',
    origin: [90.25718, 23.84713] as Point,
  },
  bhayli: {
    roads: 'data/processed/bhayli/transport_network/bhayli_roads_buffer_2km.geojson',
    facilities: 'data/processed/bhayli/essential_facilities/bhayli_healthcare_facilities.geojson',
    stable: 'data/processed/bhayli/hydrology_robustness/transport_evidence/roads_stable_10ha.geojson',
    sensitive: 'data/processed/bhayli/hydrology_robustness/transport_evidence/roads_sensitive_10ha.geojson',
    priority: 'data/processed/bhayli/network_resilience/route_criticality_candidates.json',
    population: 'data/processed/bhayli/engineering/population_weighted_access_v1/population_access_metrics.json',
    origin: [73.12697, 22.29052] as Point,
  },
};

function keyFor(a: unknown, b: unknown) {
  return [String(a), String(b)].sort().join('|');
}
function haversine(a: Point, b: Point) {
  const rad = (v: number) => v * Math.PI / 180;
  const dLat = rad(b[1] - a[1]), dLon = rad(b[0] - a[0]);
  const q = Math.sin(dLat / 2) ** 2 + Math.cos(rad(a[1])) * Math.cos(rad(b[1])) * Math.sin(dLon / 2) ** 2;
  return 6371000 * 2 * Math.atan2(Math.sqrt(q), Math.sqrt(1 - q));
}
function speedFor(highway: string, maxspeed: unknown) {
  const parsed = Number(String(maxspeed ?? '').replace(/[^\d.]/g, ''));
  if (Number.isFinite(parsed) && parsed > 0 && parsed < 130) return parsed;
  const defaults: Record<string, number> = { motorway: 70, trunk: 50, primary: 40, secondary: 35, tertiary: 30, residential: 20, living_street: 10, service: 15, unclassified: 20 };
  return defaults[highway] ?? 20;
}
type SnapInput = { id: string; point: Point };
type SnappedPoint = { node: string; distance: number };
type SnappedGraph = { adjacency: Map<string, Edge[]>; snapped: Map<string, SnappedPoint> };

export function normalizeOsmRoadDirection(edge: Edge, onewayValue: unknown): Edge {
  const tag = String(onewayValue ?? '').trim().toLowerCase();
  if (tag === '-1') {
    return { ...edge, u: edge.v, v: edge.u, coords: [...edge.coords].reverse(), oneway: true };
  }
  return { ...edge, oneway: ['yes', '1', 'true'].includes(tag) };
}

export function parseRoadFeatures(features: Feature[]): Edge[] {
  const edges: Edge[] = [];
  features.forEach((feature, index) => {
    const properties = feature.properties ?? {};
    const u = String(properties.u ?? ''), v = String(properties.v ?? '');
    const coordinates = feature.geometry?.coordinates;
    if (!u || !v || !Array.isArray(coordinates) || coordinates.length < 2 ||
        !coordinates.every((point) => Array.isArray(point) && point.length >= 2 &&
          Number.isFinite(Number(point[0])) && Number.isFinite(Number(point[1])))) return;
    const key = keyFor(u, v);
    const highway = String(properties.highway ?? 'unclassified');
    const edge = normalizeOsmRoadDirection({
      id: [String(properties.osm_type ?? 'way'), String(properties.id ?? index), u, v, String(index)].join(':'),
      key, u, v,
      length: Number(properties.length) || haversine(coordinates[0] as Point, coordinates[coordinates.length - 1] as Point),
      coords: coordinates as Point[],
      highway,
      name: String(properties.name ?? highway + ' road'),
      speed: speedFor(highway, properties.maxspeed),
      oneway: false,
    }, properties.oneway);
    edges.push(edge);
  });
  return edges;
}

function pointInRing(point: Point, ring: Point[]) {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const a = ring[i], b = ring[j];
    if ((a[1] > point[1]) !== (b[1] > point[1]) &&
        point[0] < ((b[0] - a[0]) * (point[1] - a[1])) / (b[1] - a[1]) + a[0]) inside = !inside;
  }
  return inside;
}

function polygonInteriorPoint(rings: unknown): Point | null {
  if (!Array.isArray(rings) || !Array.isArray(rings[0])) return null;
  const outer = (rings[0] as unknown[]).filter((value): value is Point =>
    Array.isArray(value) && value.length >= 2 &&
    Number.isFinite(Number(value[0])) && Number.isFinite(Number(value[1])),
  );
  if (outer.length < 4) return null;
  const holes = rings.slice(1).map((ring) => Array.isArray(ring) ? ring as Point[] : []);
  const ys = [...new Set(outer.map((point) => point[1]))].sort((a, b) => a - b);
  let best: { point: Point; width: number } | null = null;
  for (let i = 1; i < ys.length; i++) {
    const y = (ys[i - 1] + ys[i]) / 2;
    const intersections: number[] = [];
    for (let j = 0; j < outer.length; j++) {
      const a = outer[j], b = outer[(j + 1) % outer.length];
      if ((a[1] > y) !== (b[1] > y)) intersections.push(a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1]));
    }
    intersections.sort((a, b) => a - b);
    for (let j = 1; j < intersections.length; j += 2) {
      const width = intersections[j] - intersections[j - 1];
      const point: Point = [(intersections[j] + intersections[j - 1]) / 2, y];
      if (width > 0 && !holes.some((hole) => hole.length >= 4 && pointInRing(point, hole)) &&
          (!best || width > best.width)) best = { point, width };
    }
  }
  return best?.point ?? null;
}

function representativeFacilityPoint(geometry: Feature['geometry']): Point | null {
  if (geometry?.type === 'Point') {
    const point = geometry.coordinates as unknown;
    if (Array.isArray(point) && point.length >= 2 &&
        Number.isFinite(Number(point[0])) && Number.isFinite(Number(point[1]))) return [Number(point[0]), Number(point[1])];
    return null;
  }
  if (geometry?.type === 'Polygon') return polygonInteriorPoint(geometry.coordinates);
  if (geometry?.type === 'MultiPolygon' && Array.isArray(geometry.coordinates)) {
    const polygons = geometry.coordinates as unknown[][];
    const largest = polygons.map((polygon) => {
      const ring = Array.isArray(polygon[0]) ? polygon[0] as Point[] : [];
      let area = 0;
      for (let i = 0; i < ring.length; i++) {
        const a = ring[i], b = ring[(i + 1) % ring.length];
        area += a[0] * b[1] - b[0] * a[1];
      }
      return { point: polygonInteriorPoint(polygon), area: Math.abs(area) / 2 };
    }).filter((item): item is { point: Point; area: number } => item.point !== null)
      .sort((a, b) => b.area - a.area);
    return largest[0]?.point ?? null;
  }
  return null;
}

export function parseFacilityFeatures(features: Feature[]): Facility[] {
  return features.map((feature, index) => {
    const properties = feature.properties ?? {};
    const point = representativeFacilityPoint(feature.geometry);
    if (!point) return null;
    return {
      id: properties.id === undefined ? String(index) : (properties.osm_type ? String(properties.osm_type) + ':' : '') + String(properties.id),
      name: String(properties.name ?? properties.amenity ?? 'Unnamed healthcare facility'),
      category: String(properties.facility_category ?? properties.amenity ?? properties.healthcare ?? 'healthcare'),
      point,
      node: '',
      snapMetres: 0,
    };
  }).filter((facility): facility is Facility => facility !== null);
}

function projectToSegment(point: Point, a: Point, b: Point) {
  const latScale = 111320;
  const lonScale = 111320 * Math.cos(point[1] * Math.PI / 180);
  const ax = (a[0] - point[0]) * lonScale, ay = (a[1] - point[1]) * latScale;
  const bx = (b[0] - point[0]) * lonScale, by = (b[1] - point[1]) * latScale;
  const dx = bx - ax, dy = by - ay, denominator = dx * dx + dy * dy;
  const t = denominator > 0 ? Math.max(0, Math.min(1, -(ax * dx + ay * dy) / denominator)) : 0;
  const coordinate: Point = [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
  return { coordinate, t, distance: haversine(point, coordinate) };
}

export function buildSnappedGraph(roads: Edge[], snapPoints: SnapInput[]): SnappedGraph {
  const snapped = new Map<string, SnappedPoint>();
  const assignments = new Map<string, { edge: Edge; along: number; coordinate: Point; distance: number }>();
  const lengths = new Map<Edge, number[]>();
  for (const edge of roads) {
    const segmentLengths: number[] = [];
    for (let i = 1; i < edge.coords.length; i++) segmentLengths.push(haversine(edge.coords[i - 1], edge.coords[i]));
    lengths.set(edge, segmentLengths);
  }
  for (const input of snapPoints) {
    let best: { edge: Edge; along: number; coordinate: Point; distance: number } | null = null;
    for (const edge of roads) {
      const segmentLengths = lengths.get(edge) ?? [];
      let traversed = 0;
      for (let i = 1; i < edge.coords.length; i++) {
        const projection = projectToSegment(input.point, edge.coords[i - 1], edge.coords[i]);
        const segmentLength = segmentLengths[i - 1] ?? 0;
        const candidate = { edge, along: traversed + segmentLength * projection.t, coordinate: projection.coordinate, distance: projection.distance };
        if (!best || candidate.distance < best.distance) best = candidate;
        traversed += segmentLength;
      }
    }
    if (best) assignments.set(input.id, best);
  }
  const pointsByEdge = new Map<Edge, { id: string; along: number; coordinate: Point; distance: number }[]>();
  for (const [id, assignment] of assignments) {
    const list = pointsByEdge.get(assignment.edge) ?? [];
    list.push({ id, ...assignment });
    pointsByEdge.set(assignment.edge, list);
  }
  const adjacency = new Map<string, Edge[]>();
  const addDirected = (edge: Edge) => { const list = adjacency.get(edge.u) ?? []; list.push(edge); adjacency.set(edge.u, list); };
  for (const edge of roads) {
    const segmentLengths = lengths.get(edge) ?? [];
    const totalGeometryLength = segmentLengths.reduce((sum, value) => sum + value, 0);
    const splits = (pointsByEdge.get(edge) ?? []).sort((a, b) => a.along - b.along);
    const chain: { node: string; coordinate: Point; along: number }[] = [{ node: edge.u, coordinate: edge.coords[0], along: 0 }];
    let previousSplit: { node: string; along: number } | null = null;
    for (const split of splits) {
      let node: string;
      if (previousSplit && Math.abs(split.along - previousSplit.along) <= 0.5) node = previousSplit.node;
      else if (split.along <= 0.5) node = edge.u;
      else if (totalGeometryLength - split.along <= 0.5) node = edge.v;
      else node = 'snap:' + edge.id + ':' + split.id;
      snapped.set(split.id, { node, distance: split.distance });
      if (node !== edge.v && chain[chain.length - 1].node !== node) chain.push({ node, coordinate: split.coordinate, along: split.along });
      previousSplit = { node, along: split.along };
    }
    chain.push({ node: edge.v, coordinate: edge.coords[edge.coords.length - 1], along: totalGeometryLength });
    for (let i = 1; i < chain.length; i++) {
      const from = chain[i - 1], to = chain[i];
      const fraction = totalGeometryLength > 0 ? (to.along - from.along) / totalGeometryLength : 0;
      const pieceCoords: Point[] = [from.coordinate];
      let traversed = 0;
      for (let vertex = 1; vertex < edge.coords.length - 1; vertex++) {
        traversed += segmentLengths[vertex - 1] ?? 0;
        if (traversed > from.along && traversed < to.along) pieceCoords.push(edge.coords[vertex]);
      }
      pieceCoords.push(to.coordinate);
      const piece: Edge = { ...edge, u: from.node, v: to.node, length: edge.length * fraction, coords: pieceCoords };
      addDirected(piece);
      if (!edge.oneway && from.node !== to.node) addDirected({ ...piece, u: to.node, v: from.node, coords: [...piece.coords].reverse() });
    }
  }
  return { adjacency, snapped };
}
export function shortestPath(adjacency: Map<string, Edge[]>, start: string, end: string, closed: Set<string>): Route {
  if (!start || !end) return null;
  const distances = new Map<string, number>([[start, 0]]);
  const previous = new Map<string, { node: string; edge: Edge }>();
  const heap: { node: string; distance: number }[] = [];
  const push = (item: { node: string; distance: number }) => {
    heap.push(item);
    let index = heap.length - 1;
    while (index > 0) {
      const parent = Math.floor((index - 1) / 2);
      if (heap[parent].distance <= heap[index].distance) break;
      [heap[parent], heap[index]] = [heap[index], heap[parent]];
      index = parent;
    }
  };
  const pop = () => {
    const first = heap[0];
    const last = heap.pop();
    if (heap.length && last) {
      heap[0] = last;
      let index = 0;
      while (true) {
        const left = index * 2 + 1, right = left + 1;
        let smallest = index;
        if (left < heap.length && heap[left].distance < heap[smallest].distance) smallest = left;
        if (right < heap.length && heap[right].distance < heap[smallest].distance) smallest = right;
        if (smallest === index) break;
        [heap[index], heap[smallest]] = [heap[smallest], heap[index]];
        index = smallest;
      }
    }
    return first;
  };
  push({ node: start, distance: 0 });
  while (heap.length) {
    const current = pop();
    if (!current) break;
    if (current.distance !== distances.get(current.node)) continue;
    if (current.node === end) break;
    for (const edge of adjacency.get(current.node) ?? []) {
      if (closed.has(edge.key)) continue;
      const next = edge.v;
      const nextDistance = current.distance + edge.length;
      if (nextDistance < (distances.get(next) ?? Infinity)) {
        distances.set(next, nextDistance);
        previous.set(next, { node: current.node, edge });
        push({ node: next, distance: nextDistance });
      }
    }
  }
  const distance = distances.get(end);
  if (distance === undefined) return null;
  const nodes = [end];
  let cursor = end;
  while (cursor !== start) {
    const step = previous.get(cursor);
    if (!step) return null;
    cursor = step.node;
    nodes.push(cursor);
  }
  nodes.reverse();
  const edges: Edge[] = [];
  for (let i = 1; i < nodes.length; i++) {
    const edge = previous.get(nodes[i])?.edge;
    if (!edge) return null;
    edges.push(edge);
  }
  const minutes = edges.reduce((sum, edge) => sum + edge.length / 1000 / edge.speed * 60, 0);
  return { distance, minutes, nodes, edges };
}

export function shortestDistances(adjacency: Map<string, Edge[]>, start: string, closed: Set<string>) {
  const distances = new Map<string, number>([[start, 0]]);
  const heap: { node: string; distance: number }[] = [];
  const push = (item: { node: string; distance: number }) => {
    heap.push(item);
    let index = heap.length - 1;
    while (index > 0) {
      const parent = Math.floor((index - 1) / 2);
      if (heap[parent].distance <= heap[index].distance) break;
      [heap[parent], heap[index]] = [heap[index], heap[parent]];
      index = parent;
    }
  };
  const pop = () => {
    const first = heap[0], last = heap.pop();
    if (heap.length && last) {
      heap[0] = last;
      let index = 0;
      while (true) {
        const left = index * 2 + 1, right = left + 1;
        let smallest = index;
        if (left < heap.length && heap[left].distance < heap[smallest].distance) smallest = left;
        if (right < heap.length && heap[right].distance < heap[smallest].distance) smallest = right;
        if (smallest === index) break;
        [heap[index], heap[smallest]] = [heap[smallest], heap[index]];
        index = smallest;
      }
    }
    return first;
  };
  push({ node: start, distance: 0 });
  while (heap.length) {
    const current = pop();
    if (!current || current.distance !== distances.get(current.node)) continue;
    for (const edge of adjacency.get(current.node) ?? []) {
      if (closed.has(edge.key)) continue;
      const nextDistance = current.distance + edge.length;
      if (nextDistance < (distances.get(edge.v) ?? Infinity)) {
        distances.set(edge.v, nextDistance);
        push({ node: edge.v, distance: nextDistance });
      }
    }
  }
  return distances;
}

function formatKm(metres: number) { return (metres / 1000).toFixed(2) + ' km'; }

function interventionRecommendation(disconnected: number, extra: number) {
  if (disconnected > 0) return 'Critical access risk: field-verify the drainage crossing and protect or upgrade a redundant route before this link is unavailable.';
  if (extra >= 5000) return 'High detour burden: inspect inlet/culvert capacity and improve continuity of the nearest alternate corridor.';
  if (extra > 5) return 'Moderate access penalty: verify local drainage maintenance and keep the alternate route passable.';
  return 'Verify the flow-corridor intersection on site before committing capital works; monitor and maintain local drainage.';
}

export function routeGeometry(route: Route) {
  if (!route || route.edges.length === 0) return [] as Point[];
  const points: Point[] = [];
  for (const edge of route.edges) {
    if (!points.length) points.push(...edge.coords);
    else points.push(...edge.coords.slice(1));
  }
  return points;
}

export default function NetworkAnalysis({ studyId, studyName }: Props) {
  const [roads, setRoads] = useState<Edge[]>([]);
  const [facilities, setFacilities] = useState<Facility[]>([]);
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [populationMetrics, setPopulationMetrics] = useState<PopulationMetrics | null>(null);
  const [selectedClosures, setSelectedClosures] = useState<string[]>([]);
  const [autoScenarioApplied, setAutoScenarioApplied] = useState(false);
  const [selectedFacility, setSelectedFacility] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [origin, setOrigin] = useState<Point>(SOURCES[studyId].origin);
  const [originText, setOriginText] = useState({ lat: String(SOURCES[studyId].origin[1]), lon: String(SOURCES[studyId].origin[0]) });
  const mapHost = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const overlayRef = useRef<L.LayerGroup | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true); setError(''); setRoads([]); setFacilities([]); setCandidates([]); setPopulationMetrics(null); setSelectedClosures([]); setAutoScenarioApplied(false);
    const source = SOURCES[studyId];
    async function load() {
      try {
        const paths = [source.roads, source.facilities, source.stable, source.sensitive, source.priority, source.population];
        const responses = await Promise.all(paths.map((path) => fetch(RAW + path)));
        const failed = responses.find((response) => !response.ok);
        if (failed) throw new Error('A committed network or population dataset could not be loaded (HTTP ' + failed.status + ').');
        const [roadData, facilityData, stableData, sensitiveData, priorityData, populationData] = await Promise.all([
          responses[0].json() as Promise<Collection>,
          responses[1].json() as Promise<Collection>,
          responses[2].json() as Promise<Collection>,
          responses[3].json() as Promise<Collection>,
          responses[4].json() as Promise<{ candidates?: { key: string }[] }>,
          responses[5].json() as Promise<PopulationMetrics>,
        ]);
        const edgeList = parseRoadFeatures(roadData.features ?? []);
        const facilityList = parseFacilityFeatures(facilityData.features ?? []);
        const edgeKeys = new Set(edgeList.map((edge) => edge.key));
        const candidateMap = new Map<string, Candidate>();
        for (const [data, stable] of [[stableData, true], [sensitiveData, false]] as [Collection, boolean][]) {
          for (const feature of data.features ?? []) {
            const p = feature.properties ?? {}, u = String(p.u ?? ''), v = String(p.v ?? '');
            if (!u || !v) continue;
            const key = keyFor(u, v);
            if (!edgeKeys.has(key)) continue;
            const exposure = Number(p.intersect_length_m ?? p.length_inside_m ?? p.length ?? 0);
            const existing = candidateMap.get(key);
            candidateMap.set(key, { key, label: String(p.name ?? p.highway ?? 'Mapped road link'), exposure: Math.max(exposure, existing?.exposure ?? 0), highway: String(p.highway ?? 'road'), stable: stable || Boolean(existing?.stable) });
          }
        }
        const allCandidates = Array.from(candidateMap.values());
        const stableCandidates = allCandidates.filter((item) => item.stable).sort((a, b) => b.exposure - a.exposure).slice(0, 15);
        const sensitiveCandidates = allCandidates.filter((item) => !item.stable).sort((a, b) => b.exposure - a.exposure).slice(0, 15);
        const priorityKeys = (priorityData.candidates ?? []).map((item) => String(item.key));
        const candidateList = priorityKeys.length
          ? priorityKeys.map((key) => candidateMap.get(key)).filter((item): item is Candidate => Boolean(item))
          : [...stableCandidates, ...sensitiveCandidates];
        if (cancelled) return;
        setRoads(edgeList); setFacilities(facilityList); setCandidates(candidateList); setPopulationMetrics(populationData);
        if (facilityList.length) setSelectedFacility(facilityList[0].id);

        if (!edgeList.length) throw new Error('The road dataset loaded but did not contain routable u/v segments.');
        if (!facilityList.length) throw new Error('The facility dataset loaded but contained no point facilities that could be snapped to the road graph.');
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Unable to load network datasets.');
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void load();
    return () => { cancelled = true; };
  }, [studyId]);

  useEffect(() => {
    const point = SOURCES[studyId].origin;
    setOrigin(point);
    setOriginText({ lat: String(point[1]), lon: String(point[0]) });
  }, [studyId]);

  const snapInputs = useMemo(() => [
    { id: 'origin', point: origin },
    ...facilities.map((facility) => ({ id: 'facility:' + facility.id, point: facility.point })),
  ], [origin, facilities]);
  const snappedNetwork = useMemo(() => buildSnappedGraph(roads, snapInputs), [roads, snapInputs]);
  const graph = snappedNetwork.adjacency;
  const snappedOrigin = snappedNetwork.snapped.get('origin') ?? { node: '', distance: Infinity };
  const routedFacilities = useMemo(() => facilities.map((facility) => {
    const snap = snappedNetwork.snapped.get('facility:' + facility.id);
    return { ...facility, node: snap?.node ?? '', snapMetres: snap?.distance ?? Infinity };
  }).filter((facility) => Boolean(facility.node)), [facilities, snappedNetwork]);
  const baselineDistanceMap = useMemo(() => {
    if (!roads.length || !snappedOrigin.node) return new Map<string, number>();
    return shortestDistances(graph, snappedOrigin.node, new Set());
  }, [roads, graph, snappedOrigin.node]);
  const candidateImpacts = useMemo(() => {
    if (!candidates.length || !snappedOrigin.node || !routedFacilities.length) return [];
    return candidates.map((candidate) => {
      const after = shortestDistances(graph, snappedOrigin.node, new Set([candidate.key]));
      let disconnected = 0, extra = 0;
      routedFacilities.forEach((facility) => {
        const beforeDistance = baselineDistanceMap.get(facility.node);
        const afterDistance = after.get(facility.node);
        if (beforeDistance !== undefined && afterDistance === undefined) disconnected += 1;
        else if (beforeDistance !== undefined && afterDistance !== undefined) extra += Math.max(0, afterDistance - beforeDistance);
      });
      return { ...candidate, disconnected, extra };
    }).sort((a, b) => b.disconnected - a.disconnected || b.extra - a.extra || b.exposure - a.exposure);
  }, [candidates, graph, snappedOrigin.node, routedFacilities, baselineDistanceMap]);
  useEffect(() => {
    if (loading || error || autoScenarioApplied || !candidateImpacts.length) return;
    setSelectedClosures([candidateImpacts[0].key]);
    setAutoScenarioApplied(true);
  }, [loading, error, autoScenarioApplied, candidateImpacts]);

  const closures = useMemo(() => new Set(selectedClosures), [selectedClosures]);
  const disruptedDistanceMap = useMemo(() => {
    if (!roads.length || !snappedOrigin.node) return new Map<string, number>();
    return shortestDistances(graph, snappedOrigin.node, closures);
  }, [roads, graph, closures, snappedOrigin.node]);
  const selected = routedFacilities.find((facility) => facility.id === selectedFacility) ?? routedFacilities[0];
  const selectedBaseline = useMemo(
    () => selected && snappedOrigin.node ? shortestPath(graph, snappedOrigin.node, selected.node, new Set()) : null,
    [selected?.node, graph, snappedOrigin.node],
  );
  const selectedDisrupted = useMemo(
    () => selected && snappedOrigin.node ? shortestPath(graph, snappedOrigin.node, selected.node, closures) : null,
    [selected?.node, graph, snappedOrigin.node, closures],
  );
  const matrix = routedFacilities.map((facility) => {
    const beforeDistance = baselineDistanceMap.get(facility.node);
    const afterDistance = disruptedDistanceMap.get(facility.node);
    return { facility, beforeDistance, afterDistance, delta: beforeDistance !== undefined && afterDistance !== undefined ? afterDistance - beforeDistance : null };
  }).sort((a, b) => {
    const impact = (row: { beforeDistance: number | undefined; afterDistance: number | undefined; delta: number | null }) => row.beforeDistance !== undefined && row.afterDistance === undefined ? Number.POSITIVE_INFINITY : row.delta ?? -1;
    return impact(b) - impact(a);
  });
  const impacted = matrix.filter((row) => row.beforeDistance !== undefined && row.afterDistance === undefined).length;
  const detoured = matrix.filter((row) => row.beforeDistance !== undefined && row.afterDistance !== undefined && (row.delta ?? 0) > 5).length;
  const rankedInterventions = selectedClosures.map((key) => candidateImpacts.find((item) => item.key === key)).filter((item): item is (typeof candidateImpacts)[number] => Boolean(item)).sort((a, b) => b.disconnected - a.disconnected || b.extra - a.extra || b.exposure - a.exposure);
  const selectedClosureContributions = useMemo(() => selectedClosures.map((key) => {
    const restoredClosures = new Set(selectedClosures.filter((selectedKey) => selectedKey !== key));
    const restoredDistances = shortestDistances(graph, snappedOrigin.node, restoredClosures);
    let facilitiesRecovered = 0, aggregateDistanceSaved = 0;
    routedFacilities.forEach((facility) => {
      const current = disruptedDistanceMap.get(facility.node);
      const restored = restoredDistances.get(facility.node);
      if (current === undefined && restored !== undefined) facilitiesRecovered += 1;
      else if (current !== undefined && restored !== undefined) aggregateDistanceSaved += Math.max(0, current - restored);
    });
    const candidate = candidates.find((item) => item.key === key);
    return { key, label: candidate?.label ?? key, facilitiesRecovered, aggregateDistanceSaved };
  }).sort((a, b) => b.facilitiesRecovered - a.facilitiesRecovered || b.aggregateDistanceSaved - a.aggregateDistanceSaved), [selectedClosures, graph, snappedOrigin.node, routedFacilities, disruptedDistanceMap, candidates]);

  const toggleClosure = (key: string) => setSelectedClosures((current) => current.includes(key) ? current.filter((item) => item !== key) : [...current, key]);
  const exportRows: FacilityImpactExportRow[] = matrix.map((row) => ({
    id: row.facility.id, name: row.facility.name, category: row.facility.category,
    baselineDistanceM: row.beforeDistance === undefined ? null : row.beforeDistance + row.facility.snapMetres + snappedOrigin.distance,
    disruptedDistanceM: row.afterDistance === undefined ? null : row.afterDistance + row.facility.snapMetres + snappedOrigin.distance,
    deltaM: row.beforeDistance !== undefined && row.afterDistance !== undefined ? row.afterDistance - row.beforeDistance : null,
    snapOffsetM: row.facility.snapMetres,
    impact: row.beforeDistance === undefined ? 'NO BASELINE' : row.afterDistance === undefined ? 'DISCONNECTED' : (row.delta ?? 0) > 5 ? 'DETOUR' : 'NO CHANGE',
  }));
  const scenarioReport: ScenarioExport = {
    schemaVersion: 1, generatedAt: new Date().toISOString(),
    studyArea: { id: studyId, name: studyName },
    origin: { longitude: origin[0], latitude: origin[1], roadSnapOffsetM: snappedOrigin.distance },
    scenario: { type: 'hypothetical-road-closure', closureLinkKeys: [...selectedClosures], selectedClosureCount: selectedClosures.length, disconnectedFacilityCount: impacted, detouredFacilityCount: detoured, facilityCount: matrix.length, interpretation: 'Interactive scenario calculated from the selected origin and hypothetical road-link closures. It is a network stress test, not an observed flood or live road condition.' },
    ...(populationMetrics ? { populationReference: { year: populationMetrics.population_year, source: populationMetrics.population_source, estimatedStudyPopulation: populationMetrics.population_estimate_exact_boundary, newlyUnreachablePopulation: populationMetrics.population_newly_unreachable_under_hypothetical_closure, referenceClosureWayId: populationMetrics.closure_way_id, note: 'Precomputed study-wide reference stress test; not recalculated for the interactive origin or selected closure set.' } } : {}),
    selectedLinkScreening: rankedInterventions.map((item) => ({ key: item.key, label: item.label, disconnectedFacilities: item.disconnected, aggregateAdditionalDistanceM: item.extra, exposureOverlapM: item.exposure, flowEvidence: item.stable ? 'stable' : 'sensitivity' })),
    facilityImpacts: exportRows,
  };
  const downloadExport = (filename: string, content: string, mime: string) => {
    const blob = new Blob([content], { type: mime }); const url = URL.createObjectURL(blob);
    const anchor = document.createElement('a'); anchor.href = url; anchor.download = filename;
    document.body.appendChild(anchor); anchor.click(); anchor.remove(); URL.revokeObjectURL(url);
  };
  const exportScenarioJson = () => downloadExport('r-access-' + studyId + '-scenario.json', buildScenarioJson(scenarioReport), 'application/json;charset=utf-8');
  const exportFacilityCsv = () => downloadExport('r-access-' + studyId + '-facility-impacts.csv', buildFacilityImpactCsv(exportRows), 'text/csv;charset=utf-8');
  const applyOrigin = () => {
    const lat = Number(originText.lat), lon = Number(originText.lon);
    if (!Number.isFinite(lat) || !Number.isFinite(lon) || lat < -90 || lat > 90 || lon < -180 || lon > 180) return;
    setOrigin([lon, lat]);
  };
  const routeLine = routeGeometry(selectedDisrupted);
  const baseLine = routeGeometry(selectedBaseline);
  useEffect(() => {
    if (loading || error || !mapHost.current || mapRef.current) return;
    const map = L.map(mapHost.current, { zoomControl: true, preferCanvas: true }).setView([origin[1], origin[0]], 14);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19, attribution: '&copy; OpenStreetMap contributors' }).addTo(map);
    mapRef.current = map;
    overlayRef.current = L.layerGroup().addTo(map);
    const resize = window.setTimeout(() => map.invalidateSize(), 120);
    return () => {
      window.clearTimeout(resize);
      map.remove();
      mapRef.current = null;
      overlayRef.current = null;
    };
  }, [studyId, loading, error]);

  useEffect(() => {
    const map = mapRef.current, overlay = overlayRef.current;
    if (!map || !overlay || loading || error) return;
    overlay.clearLayers();
    const bounds = L.latLngBounds([]);
    const draw = (points: Point[], color: string, weight: number, dash?: string) => {
      if (points.length < 2) return;
      const line = L.polyline(points.map((point) => [point[1], point[0]] as L.LatLngTuple), { color, weight, opacity: 0.92, dashArray: dash });
      line.addTo(overlay);
      bounds.extend(line.getBounds());
    };
    roads.filter((edge) => closures.has(edge.key)).forEach((edge) => draw(edge.coords, '#e8a63d', 5, '7 6'));
    draw(baseLine, '#55b8dc', 4);
    if (selectedClosures.length) draw(routeLine, '#ef6b5f', 5);
    L.circleMarker([origin[1], origin[0]], { radius: 7, color: '#10251c', weight: 2, fillColor: '#4cc38a', fillOpacity: 1 }).bindTooltip('Trip origin').addTo(overlay);
    routedFacilities.forEach((facility) => L.circleMarker([facility.point[1], facility.point[0]], { radius: 4, color: '#dce8ef', weight: 1, fillColor: '#526a7a', fillOpacity: 0.9 }).bindTooltip(facility.name).addTo(overlay));
    if (bounds.isValid()) map.fitBounds(bounds.pad(0.12), { maxZoom: 16 });
    else map.setView([origin[1], origin[0]], 14);
  }, [loading, error, roads, closures, baseLine, routeLine, routedFacilities, origin]);


  return (
    <section className="network-analysis" aria-label="Road network disruption analysis">
      <header className="network-head">
        <div><p className="ops-eyebrow">R-ACCESS / NETWORK ANALYSIS</p><h2>Disruption & essential-service access</h2><p>{studyName} · Browser-side graph analysis using committed OSM road and facility data</p></div>
        <span className="network-status">{loading ? 'LOADING NETWORK' : error ? 'DATA ERROR' : roads.length.toLocaleString() + ' ROAD LINKS'}</span>
      </header>
      <div className="network-disclaimer">SCENARIO MODEL · Road closures are hypothetical. Flow-corridor intersections indicate screening candidates, not confirmed floodwater or live road conditions. Estimated travel times use indicative road-class speeds, not measured traffic.</div>
      {loading && <div className="network-empty">Loading roads, facilities and terrain-derived exposure candidates…</div>}
      {error && <div className="network-error" role="alert">{error}</div>}
      {!loading && !error && <>
        <div className="network-controls">
          <div className="network-origin">
            <strong>TRIP ORIGIN</strong>
            <label>Latitude<input aria-label="Origin latitude" value={originText.lat} onChange={(event) => setOriginText((current) => ({ ...current, lat: event.target.value }))} /></label>
            <label>Longitude<input aria-label="Origin longitude" value={originText.lon} onChange={(event) => setOriginText((current) => ({ ...current, lon: event.target.value }))} /></label>
            <button type="button" onClick={applyOrigin}>Set origin</button>
            <small>Snapped to nearest road segment · {Math.round(snappedOrigin.distance)} m offset{snappedOrigin.distance > 250 ? ' · WARNING: origin is more than 250 m from mapped roads' : ''}</small>
          </div>
          <div className="network-closure">
            <strong>SIMULATE FLOOD-RELATED ROAD CLOSURES</strong>
            <p>Select pre-screened road links that intersect stable or sensitivity-tested flow corridors. Their access impacts are recalculated for the active origin; these are hypothetical closures, not observed floods.</p>
            <div className="network-candidate-list">
              {candidateImpacts.slice(0, 12).map((candidate) => <label key={candidate.key}>
                <input type="checkbox" checked={selectedClosures.includes(candidate.key)} onChange={() => toggleClosure(candidate.key)} />
                <span><b>{candidate.label}</b><small>{candidate.highway} · {Math.round(candidate.exposure)} m overlap · {candidate.disconnected} facilities disconnected · {formatKm(candidate.extra)} aggregate detour · {candidate.stable ? 'stable flow' : 'sensitivity'}</small></span>
              </label>)}
            </div>
            <button type="button" className="network-clear" onClick={() => setSelectedClosures([])} disabled={!selectedClosures.length}>Clear simulated closures</button>
          </div>
        </div>
        <div className="network-kpis">
          <div><span>FACILITIES ANALYSED</span><strong>{routedFacilities.length}</strong></div>
          <div><span>FACILITIES DISCONNECTED</span><strong data-alert={impacted > 0}>{impacted}</strong></div>
          <div><span>FACILITIES WITH DETOUR</span><strong>{detoured}</strong></div>
          <div><span>SIMULATED CLOSURES</span><strong>{selectedClosures.length}</strong></div>
        </div>
        <div className="network-export-bar">
          <div><strong>SCENARIO OUTPUT</strong><small>Export the active origin, closure selection and facility-level results</small></div>
          <div><button type="button" onClick={exportScenarioJson}>Export scenario JSON</button><button type="button" onClick={exportFacilityCsv}>Export facility CSV</button></div>
        </div>
        {populationMetrics && <article className="network-card network-population">
          <div className="network-card-title"><div><span>POPULATION-WEIGHTED HEALTHCARE ACCESS · {populationMetrics.population_year}</span><h3>Study-wide population access baseline</h3></div><small>WorldPop model · 100 m cells</small></div>
          <p className="network-muted">Precomputed reference stress test for this study area. This panel is independent of the interactive origin and closure checkboxes above; its reference closure is not the currently selected scenario.</p>
          <div className="network-kpis network-population-kpis">
            <div><span>ESTIMATED STUDY POPULATION</span><strong>{Math.round(populationMetrics.population_estimate_exact_boundary).toLocaleString()}</strong></div>
            <div><span>POPULATION WITH BASELINE ROUTE</span><strong>{Math.round(populationMetrics.population_with_baseline_route).toLocaleString()}</strong><small>{(populationMetrics.population_with_baseline_route / populationMetrics.population_estimate_exact_boundary * 100).toFixed(1)}% of modelled study population</small></div>
            <div><span>NEWLY UNREACHABLE IN REFERENCE TEST</span><strong>{Math.round(populationMetrics.population_newly_unreachable_under_hypothetical_closure).toLocaleString()}</strong></div>
            <div><span>BASELINE UNREACHABLE</span><strong>{Math.round(populationMetrics.baseline_unreachable_population).toLocaleString()}</strong></div>
          </div>
          <div className="network-route-stats">
            <div><small>WEIGHTED MEAN NETWORK DISTANCE · BASELINE</small><b>{formatKm(populationMetrics.population_weighted_mean_nearest_healthcare_distance_baseline_m)}</b></div>
            <div><small>WEIGHTED MEAN NETWORK DISTANCE · REFERENCE CLOSURE</small><b>{formatKm(populationMetrics.population_weighted_mean_nearest_healthcare_distance_closure_m)}</b></div>
            <div><small>POPULATION-WEIGHTED MEAN DETOUR</small><b>{formatKm(populationMetrics.population_weighted_mean_detour_m)}</b></div>
          </div>
          <p className="network-route-note">Reference closure: OSM way {populationMetrics.closure_way_id}{populationMetrics.closure_segment_length_m ? ' · ' + Math.round(populationMetrics.closure_segment_length_m) + ' m segment' : ''} · {Math.round(populationMetrics.population_with_longer_nearest_healthcare_route).toLocaleString()} people have a longer nearest-healthcare route · population-weighted P90 road snap: {Math.round(populationMetrics.population_weighted_p90_nearest_road_snap_m)} m · maximum cell snap: {Math.round(populationMetrics.maximum_population_cell_snap_distance_m)} m.</p>
          <details className="details"><summary>Population model and interpretation limits</summary><p>{populationMetrics.interpretation}</p><ul>{populationMetrics.limitations.map((limitation) => <li key={limitation}>{limitation}</li>)}</ul></details>
          <p className="network-method">Source: {populationMetrics.population_source}. Population is modelled and boundary-weighted, not a census count. Distances are network distances, not travel times; this precomputed closure is hypothetical, not an observed flood impact.</p>
        </article>}
        <div className="network-route-grid">
          <article className="network-card">
            <div className="network-card-title"><div><span>ROUTE COMPARISON</span><h3>Baseline vs disrupted access</h3></div><select aria-label="Facility destination" value={selected?.id ?? ''} onChange={(event) => setSelectedFacility(event.target.value)}>{facilities.map((facility) => <option key={facility.id} value={facility.id}>{facility.name}</option>)}</select></div>
            {selected && <div className="network-route-stats">
              <div><small>BASELINE DISTANCE</small><b>{selectedBaseline ? formatKm(selectedBaseline.distance + selected.snapMetres + snappedOrigin.distance) : 'Unreachable'}</b><small>{selectedBaseline ? Math.round(selectedBaseline.minutes) + ' min indicative' : 'No connected route'}</small></div>
              <div><small>DISRUPTED DISTANCE</small><b>{selectedDisrupted ? formatKm(selectedDisrupted.distance + selected.snapMetres + snappedOrigin.distance) : 'UNREACHABLE'}</b><small>{selectedDisrupted ? Math.round(selectedDisrupted.minutes) + ' min indicative' : 'No route after closures'}</small></div>
              <div><small>ACCESS IMPACT</small><b>{selectedBaseline && selectedDisrupted ? (selectedDisrupted.distance - selectedBaseline.distance > 0 ? '+' + formatKm(selectedDisrupted.distance - selectedBaseline.distance) : 'No detour') : selectedBaseline ? 'Disconnected' : 'No baseline'}</b><small>Network distance change</small></div>
            </div>}
            <div className="network-route-legend"><span><i className="network-line-base" /> Baseline shortest path</span><span><i className="network-line-alt" /> Disrupted shortest path</span></div>
            <div className="network-route-note">Route node count: {baseLine.length} baseline / {routeLine.length} disrupted · blue = baseline, red = disrupted, amber dashed = simulated closure.</div>
            <div ref={mapHost} className="network-map" aria-label="Map showing baseline and disrupted routes" />
          </article>
          <article className="network-card">
            <div className="network-card-title"><div><span>INTERVENTION PRIORITY</span><h3>Selected closure link ranking</h3></div><small>Individual link stress tests</small></div>
            {selectedClosureContributions.length > 0 && <>
              <p className="network-muted">Marginal contribution in the currently selected multi-closure scenario: each row temporarily restores one selected link while keeping the other selected links closed. Results are context-dependent and not additive.</p>
              <div className="network-table-wrap"><table><thead><tr><th>Selected link restored</th><th>Facilities recovered</th><th>Aggregate distance saved</th></tr></thead><tbody>
                {selectedClosureContributions.map((item) => <tr key={item.key}><td>{item.label}</td><td>{item.facilitiesRecovered}</td><td>{formatKm(item.aggregateDistanceSaved)}</td></tr>)}
              </tbody></table></div>
            </>}
            {rankedInterventions.length ? <><p className="network-muted">Single-link stress tests from the active origin, ranked independently. These values are not additive.</p><ol className="network-priority">{rankedInterventions.map((item, index) => <li key={item.key}><b>{index + 1}. {item.label ?? 'Road link'}</b><span>{item.disconnected} facilities disconnected · {formatKm(item.extra)} aggregate detour</span><small>{interventionRecommendation(item.disconnected, item.extra)}</small></li>)}</ol></> : <p className="network-muted">Select exposure-screened links to calculate individual and combined-scenario accessibility impacts.</p>}
          </article>
        </div>
        <article className="network-card network-matrix">
          <div className="network-card-title"><div><span>FACILITY ACCESSIBILITY IMPACT MATRIX</span><h3>Reachability before and after disruption</h3></div><small>{matrix.length} facilities · healthcare points</small></div>
          <div className="network-table-wrap"><table><thead><tr><th>Facility</th><th>Category</th><th>Baseline</th><th>Disrupted</th><th>Distance change</th><th>Road snap offset</th><th>Impact</th></tr></thead><tbody>
            {matrix.map((row) => <tr key={row.facility.id}><td>{row.facility.name}</td><td>{row.facility.category}</td><td>{row.beforeDistance !== undefined ? formatKm(row.beforeDistance + row.facility.snapMetres + snappedOrigin.distance) : '—'}</td><td>{row.afterDistance !== undefined ? formatKm(row.afterDistance + row.facility.snapMetres + snappedOrigin.distance) : '—'}</td><td>{row.delta === null ? '—' : row.delta > 5 ? '+' + formatKm(row.delta) : '0.00 km'}</td><td>{Math.round(row.facility.snapMetres)} m{row.facility.snapMetres > 250 ? ' · verify' : ''}</td><td><span data-impact={row.beforeDistance === undefined ? 'unknown' : row.afterDistance === undefined ? 'critical' : (row.delta ?? 0) > 5 ? 'detour' : 'stable'}>{row.beforeDistance === undefined ? 'NO BASELINE' : row.afterDistance === undefined ? 'DISCONNECTED' : (row.delta ?? 0) > 5 ? 'DETOUR' : 'NO CHANGE'}</span></td></tr>)}
          </tbody></table></div>
        </article>
        <p className="network-method">Method: OSM road segments are connected by their u/v node identifiers; origin and facilities are projected onto their nearest road segment, splitting it into routable sub-edges; Dijkstra shortest paths are recalculated with selected links removed. Distances are network lengths plus endpoint snap distances. Population served is not inferred because no validated population-to-origin allocation is loaded in this browser module.</p>
      </>}
    </section>
  );
}
