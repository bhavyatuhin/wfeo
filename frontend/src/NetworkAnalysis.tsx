import { useEffect, useMemo, useRef, useState } from 'react';
import L from 'leaflet';
import CriticalityPanel from './CriticalityPanel';
import EvidenceValidationPanel from './EvidenceValidationPanel';
import { buildFacilityImpactCsv, buildScenarioJson, type FacilityImpactExportRow, type ScenarioExport } from './ScenarioExport';
import { DEPTH_SPEED_MODEL, shortestTimePath, shortestTravelTimes, speedAtStandingWaterDepth } from './FloodTransportModel';

type Point = [number, number];
type Feature = { type: string; properties: Record<string, unknown>; geometry: { type: string; coordinates: any } };
type Collection = { type: string; features: Feature[] };
export type Edge = { id: string; key: string; endpointKey: string; wayId: string; osmType: string; onewayTag: string; u: string; v: string; length: number; coords: Point[]; highway: string; name: string; speed: number; oneway: boolean; directionalityUnknown?: boolean };
type Facility = { id: string; name: string; category: string; point: Point; node: string; snapMetres: number };
type Candidate = { key: string; endpointKey: string; wayId: string; label: string; exposure: number; highway: string; stable: boolean };
export type FloodConditionPreset = 'baseline' | 'localized' | 'moderate' | 'high' | 'manual';

export const FLOOD_CONDITION_RULES: Record<Exclude<FloodConditionPreset, 'manual'>, string> = {
  baseline: 'No road links are removed. This is the undisrupted network reference.',
  localized: 'Remove the highest-overlap quartile of links intersecting conditioning-stable flow corridors; if none are available, use the highest-overlap quartile overall.',
  moderate: 'Remove all links intersecting conditioning-stable flow corridors plus the highest-overlap quartile of conditioning-sensitive links.',
  high: 'Remove every uniquely matched road link intersecting the available stable or sensitivity-tested flow-corridor layers.',
};

export function filterCandidateLinks<T extends { label: string; highway: string; wayId: string; endpointKey: string }>(candidates: T[], query: string): T[] {
  const normalized = query.trim().toLocaleLowerCase();
  if (!normalized) return candidates;
  return candidates.filter((candidate) =>
    [candidate.label, candidate.highway, candidate.wayId, candidate.endpointKey]
      .some((value) => value.toLocaleLowerCase().includes(normalized)),
  );
}

export type FacilityImpactFilter = 'all' | 'impacted' | 'disconnected';

export function filterFacilityImpactRows<T extends {
  facility: { id: string; name: string; category: string };
  beforeDistance: number | undefined;
  afterDistance: number | undefined;
  delta: number | null;
}>(rows: T[], query: string, filter: FacilityImpactFilter): T[] {
  const normalized = query.trim().toLocaleLowerCase();
  return rows.filter((row) => {
    const matchesQuery = !normalized || [row.facility.id, row.facility.name, row.facility.category]
      .some((value) => value.toLocaleLowerCase().includes(normalized));
    const disconnected = row.beforeDistance !== undefined && row.afterDistance === undefined;
    const impacted = disconnected || (row.beforeDistance !== undefined && row.afterDistance !== undefined && (row.delta ?? 0) > 5);
    const matchesFilter = filter === 'all' || (filter === 'disconnected' ? disconnected : impacted);
    return matchesQuery && matchesFilter;
  });
}

export function selectFloodConditionCandidateKeys(
  candidates: Array<{ key: string; exposure: number; stable: boolean }>,
  preset: Exclude<FloodConditionPreset, 'manual'>,
): string[] {
  if (preset === 'baseline' || candidates.length === 0) return [];
  const byExposure = (items: typeof candidates) => [...items].sort((a, b) => b.exposure - a.exposure || a.key.localeCompare(b.key));
  const topQuartile = (items: typeof candidates) => byExposure(items).slice(0, Math.max(1, Math.ceil(items.length * 0.25)));
  const stable = candidates.filter((item) => item.stable);
  const sensitive = candidates.filter((item) => !item.stable);
  if (preset === 'localized') return topQuartile(stable.length ? stable : candidates).map((item) => item.key);
  if (preset === 'moderate') return [...new Set([...stable, ...topQuartile(sensitive)].map((item) => item.key))];
  return byExposure(candidates).map((item) => item.key);
}
type RankedCandidate = { key: string; u?: string; v?: string; way_id?: string; name?: string; highway?: string; oneway?: string };
type PopulationCell = { node_id: string; population: number; snap_distance_m: number };
type PopulationCellDataset = { schema_version: number; study_area_id: string; population_year: number; population_total: number; population_source: string; cells: PopulationCell[] };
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
    roads: 'data/processed/savar/transport_network/savar_roads_buffer_2km.geojson',
    facilities: 'data/processed/savar/essential_facilities/savar_healthcare_facilities_buffer_2km.geojson',
    stable: 'data/processed/savar/hydrology_robustness/transport_evidence/roads_stable_10ha.geojson',
    sensitive: 'data/processed/savar/hydrology_robustness/transport_evidence/roads_sensitive_10ha.geojson',
    priority: 'data/processed/savar/network_resilience/route_criticality_candidates.json',
    population: 'data/processed/savar/engineering/population_weighted_access_v1/population_access_metrics.json',
    populationCells: 'data/processed/savar/engineering/population_weighted_access_v1/population_cells.json',
    origin: [90.25718, 23.84713] as Point,
  },
  bhayli: {
    roads: 'data/processed/bhayli/transport_network/bhayli_roads_buffer_2km.geojson',
    facilities: 'data/processed/bhayli/essential_facilities/bhayli_healthcare_facilities_buffer_2km.geojson',
    stable: 'data/processed/bhayli/hydrology_robustness/transport_evidence/roads_stable_10ha.geojson',
    sensitive: 'data/processed/bhayli/hydrology_robustness/transport_evidence/roads_sensitive_10ha.geojson',
    priority: 'data/processed/bhayli/network_resilience/route_criticality_candidates.json',
    population: 'data/processed/bhayli/engineering/population_weighted_access_v1/population_access_metrics.json',
    populationCells: 'data/processed/bhayli/engineering/population_weighted_access_v1/population_cells.json',
    origin: [73.12697, 22.29052] as Point,
  },
};

function keyFor(a: unknown, b: unknown) {
  return [String(a), String(b)].sort().join('|');
}
export function resolveRankedCandidateEdge(candidate: RankedCandidate, roads: Edge[]): Edge | null {
  const endpointKey = candidate.u !== undefined && candidate.v !== undefined
    ? keyFor(candidate.u, candidate.v)
    : candidate.key;
  const matches = roads.filter((edge) => !edge.directionalityUnknown && edge.endpointKey === endpointKey &&
    (candidate.way_id === undefined || edge.wayId === String(candidate.way_id)) &&
    (candidate.name === undefined || !candidate.name || edge.name === candidate.name) &&
    (candidate.highway === undefined || edge.highway === candidate.highway) &&
    (candidate.oneway === undefined || edge.onewayTag === String(candidate.oneway).trim().toLowerCase()));
  return matches.length === 1 ? matches[0] : null;
}

export function resolveExposureRoadEdge(properties: Record<string, unknown>, roads: Edge[]): Edge | null {
  const u = String(properties.u ?? ''), v = String(properties.v ?? '');
  if (!u || !v) return null;
  const endpointKey = keyFor(u, v);
  const sourceId = properties.id === undefined || properties.id === null ? null : String(properties.id);
  const sourceType = properties.osm_type === undefined || properties.osm_type === null ? null : String(properties.osm_type);
  let matches = roads.filter((edge) => !edge.directionalityUnknown && edge.endpointKey === endpointKey &&
    (sourceId === null || edge.wayId === sourceId) &&
    (sourceType === null || edge.osmType === sourceType));
  if (matches.length !== 1 && sourceId === null) {
    const name = String(properties.name ?? '');
    const highway = String(properties.highway ?? '');
    matches = roads.filter((edge) => !edge.directionalityUnknown && edge.endpointKey === endpointKey &&
      (!name || edge.name === name) && (!highway || edge.highway === highway));
  }
  return matches.length === 1 ? matches[0] : null;
}

function haversine(a: Point, b: Point) {
  const rad = (v: number) => v * Math.PI / 180;
  const dLat = rad(b[1] - a[1]), dLon = rad(b[0] - a[0]);
  const q = Math.sin(dLat / 2) ** 2 + Math.cos(rad(a[1])) * Math.cos(rad(b[1])) * Math.sin(dLon / 2) ** 2;
  return 6371000 * 2 * Math.atan2(Math.sqrt(q), Math.sqrt(1 - q));
}
export function parseMaxspeedKmh(value: unknown): number | null {
  const values = Array.isArray(value) ? value : [value];
  const parsedSpeeds: number[] = [];
  for (const raw of values) {
    if (typeof raw === 'number') {
      if (Number.isFinite(raw) && raw > 0 && raw <= 200) parsedSpeeds.push(raw);
      continue;
    }
    if (typeof raw !== 'string') continue;
    for (const part of raw.split(/[;|]/)) {
      const token = part.trim();
      // Conditional limits need a time/weather context; do not treat them as unconditional.
      if (!token || token.includes('@')) continue;
      const match = token.match(/^(\d+(?:\.\d+)?)\s*(mph|mi\/h|km\/h|kph|kmh|knots?|kn|kt)?(?:\b|$)/i);
      if (!match) continue;
      let speed = Number(match[1]);
      const unit = (match[2] ?? 'km/h').toLowerCase();
      if (unit === 'mph' || unit === 'mi/h') speed *= 1.609344;
      if (unit === 'kn' || unit === 'kt' || unit.startsWith('knot')) speed *= 1.852;
      if (Number.isFinite(speed) && speed > 0 && speed <= 200) parsedSpeeds.push(speed);
    }
  }
  // Multiple unconditional values are handled conservatively using the lowest valid limit.
  return parsedSpeeds.length ? Math.min(...parsedSpeeds) : null;
}

function speedFor(highway: string, maxspeed: unknown) {
  const parsed = parseMaxspeedKmh(maxspeed);
  if (parsed !== null) return parsed;
  const defaults: Record<string, number> = { motorway: 70, trunk: 50, primary: 40, secondary: 35, tertiary: 30, residential: 20, living_street: 10, service: 15, unclassified: 20 };
  return defaults[highway] ?? 20;
}
type SnapInput = { id: string; point: Point };
type SnappedPoint = { node: string; distance: number };
type SnappedGraph = { adjacency: Map<string, Edge[]>; snapped: Map<string, SnappedPoint> };

export function normalizeOsmRoadDirection(
  edge: Edge,
  onewayValue: unknown,
  junctionValue?: unknown,
): Edge {
  const tag = String(onewayValue ?? '').trim().toLowerCase();
  const recognizedTags = ['', 'no', '0', 'false', 'yes', '1', 'true', '-1'];
  const directionalityUnknown = !recognizedTags.includes(tag);
  if (tag === '-1') {
    return {
      ...edge,
      u: edge.v,
      v: edge.u,
      coords: [...edge.coords].reverse(),
      oneway: true,
      onewayTag: tag,
      directionalityUnknown: false,
    };
  }
  const implicitRoundabout = !tag && String(junctionValue ?? '').trim().toLowerCase() === 'roundabout';
  const oneway = ['yes', '1', 'true'].includes(tag) || implicitRoundabout;
  return { ...edge, oneway, onewayTag: tag, directionalityUnknown };
}

function polylineLengthMeters(coordinates: Point[]): number {
  let length = 0;
  for (let index = 1; index < coordinates.length; index += 1) {
    length += haversine(coordinates[index - 1], coordinates[index]);
  }
  return length;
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
    const geometryLength = polylineLengthMeters(coordinates as Point[]);
    if (!Number.isFinite(geometryLength) || geometryLength <= 0) return;
    const declaredLength = Number(properties.length);
    const length = Number.isFinite(declaredLength) && declaredLength > 0
      ? declaredLength
      : geometryLength;
    if (!Number.isFinite(length) || length <= 0) return;
    const endpointKey = keyFor(u, v);
    const wayId = String(properties.id ?? index);
    const osmType = String(properties.osm_type ?? 'way');
    const key = [osmType, wayId, u, v, String(index)].join(':');
    const highway = String(properties.highway ?? 'unclassified');
    const edge = normalizeOsmRoadDirection({
      id: key,
      key, endpointKey, wayId, osmType, onewayTag: String(properties.oneway ?? '').trim().toLowerCase(), u, v,
      length,
      coords: coordinates as Point[],
      highway,
      name: String(properties.name ?? highway + ' road'),
      speed: speedFor(highway, properties.maxspeed),
      oneway: false,
    }, properties.oneway, properties.junction);
    edges.push(edge);
  });
  return edges;
}

function polygonInteriorPoint(rings: unknown): Point | null {
  if (!Array.isArray(rings) || !Array.isArray(rings[0])) return null;
  const validRings = rings.map((ring) => Array.isArray(ring)
    ? ring.filter((value): value is Point =>
        Array.isArray(value) && value.length >= 2 &&
        Number.isFinite(Number(value[0])) && Number.isFinite(Number(value[1])),
      )
    : []).filter((ring) => ring.length >= 4);
  const outer = validRings[0];
  if (!outer) return null;
  const ys = [...new Set(validRings.flatMap((ring) => ring.map((point) => point[1])))].sort((a, b) => a - b);
  let best: { point: Point; width: number } | null = null;
  for (let i = 1; i < ys.length; i++) {
    const y = (ys[i - 1] + ys[i]) / 2;
    const intersections: number[] = [];
    for (const ring of validRings) {
      for (let j = 0; j < ring.length; j++) {
        const a = ring[j], b = ring[(j + 1) % ring.length];
        if ((a[1] > y) !== (b[1] > y)) intersections.push(a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1]));
      }
    }
    intersections.sort((a, b) => a - b);
    for (let j = 1; j < intersections.length; j += 2) {
      const width = intersections[j] - intersections[j - 1];
      const point: Point = [(intersections[j] + intersections[j - 1]) / 2, y];
      if (width > 0 && (!best || width > best.width)) best = { point, width };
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
  const routableRoads = roads.filter((edge) =>
    !edge.directionalityUnknown && Number.isFinite(edge.length) && edge.length > 0 &&
    edge.coords.length >= 2 && polylineLengthMeters(edge.coords) > 0
  );
  const snapped = new Map<string, SnappedPoint>();
  const assignments = new Map<string, { edge: Edge; along: number; coordinate: Point; distance: number }>();
  const lengths = new Map<Edge, number[]>();
  for (const edge of routableRoads) {
    const segmentLengths: number[] = [];
    for (let i = 1; i < edge.coords.length; i++) segmentLengths.push(haversine(edge.coords[i - 1], edge.coords[i]));
    lengths.set(edge, segmentLengths);
  }
  for (const input of snapPoints) {
    let best: { edge: Edge; along: number; coordinate: Point; distance: number } | null = null;
    for (const edge of routableRoads) {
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
  for (const edge of routableRoads) {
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
      if (!Number.isFinite(piece.length) || piece.length <= 0) continue;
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

export function nearestFacilityDistances(adjacency: Map<string, Edge[]>, facilities: Facility[], closed: Set<string>) {
  const reverse = new Map<string, Edge[]>();
  for (const edges of adjacency.values()) for (const edge of edges) {
    const list = reverse.get(edge.v) ?? [];
    list.push({ ...edge, u: edge.v, v: edge.u, coords: [...edge.coords].reverse() });
    reverse.set(edge.v, list);
  }
  const distances = new Map<string, number>();
  const heap: { node: string; distance: number }[] = [];
  const push = (item: { node: string; distance: number }) => {
    heap.push(item); let index = heap.length - 1;
    while (index > 0) { const parent = Math.floor((index - 1) / 2); if (heap[parent].distance <= heap[index].distance) break; [heap[parent], heap[index]] = [heap[index], heap[parent]]; index = parent; }
  };
  const pop = () => { const first = heap[0], last = heap.pop(); if (heap.length && last) { heap[0] = last; let index = 0; while (true) { const left = index * 2 + 1, right = left + 1; let smallest = index; if (left < heap.length && heap[left].distance < heap[smallest].distance) smallest = left; if (right < heap.length && heap[right].distance < heap[smallest].distance) smallest = right; if (smallest === index) break; [heap[index], heap[smallest]] = [heap[smallest], heap[index]]; index = smallest; } } return first; };
  facilities.forEach((facility) => { if (!facility.node) return; const current = distances.get(facility.node) ?? Infinity; if (facility.snapMetres < current) { distances.set(facility.node, facility.snapMetres); push({ node: facility.node, distance: facility.snapMetres }); } });
  while (heap.length) { const current = pop(); if (!current || current.distance !== distances.get(current.node)) continue; for (const edge of reverse.get(current.node) ?? []) { if (closed.has(edge.key)) continue; const next = current.distance + edge.length; if (next < (distances.get(edge.v) ?? Infinity)) { distances.set(edge.v, next); push({ node: edge.v, distance: next }); } } }
  return distances;
}

export function calculatePopulationScenario(cells: PopulationCell[], baseline: Map<string, number>, disrupted: Map<string, number>) {
  let total = 0, baselineReachable = 0, closureReachable = 0, newlyUnreachable = 0, longerRoute = 0;
  let baselineWeighted = 0, closureWeighted = 0, detourWeighted = 0, comparisonWeight = 0;
  for (const cell of cells) {
    const weight = Number(cell.population);
    if (!Number.isFinite(weight) || weight <= 0) continue;
    total += weight;
    const snap = Number(cell.snap_distance_m) || 0;
    const before = baseline.get(cell.node_id);
    const after = disrupted.get(cell.node_id);
    if (before !== undefined) { baselineReachable += weight; baselineWeighted += weight * (before + snap); }
    if (after !== undefined) { closureReachable += weight; closureWeighted += weight * (after + snap); }
    if (before !== undefined && after === undefined) newlyUnreachable += weight;
    if (before !== undefined && after !== undefined) { comparisonWeight += weight; const delta = after - before; detourWeighted += weight * delta; if (delta > 5) longerRoute += weight; }
  }
  return { total, baselineReachable, closureReachable, newlyUnreachable, longerRoute, meanBaseline: baselineReachable ? baselineWeighted / baselineReachable : null, meanClosure: closureReachable ? closureWeighted / closureReachable : null, meanDetour: comparisonWeight ? detourWeighted / comparisonWeight : null, cellCount: cells.length };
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
  const [populationCells, setPopulationCells] = useState<PopulationCell[]>([]);
  const [selectedClosures, setSelectedClosures] = useState<string[]>([]);
  const [candidateSearch, setCandidateSearch] = useState('');
  const [conditionPreset, setConditionPreset] = useState<FloodConditionPreset>('localized');
  const [waterDepthMm, setWaterDepthMm] = useState(0);
  const [autoScenarioApplied, setAutoScenarioApplied] = useState(false);
  const [selectedFacility, setSelectedFacility] = useState('');
  const [facilitySearch, setFacilitySearch] = useState('');
  const [facilityFilter, setFacilityFilter] = useState<FacilityImpactFilter>('all');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [origin, setOrigin] = useState<Point>(SOURCES[studyId].origin);
  const [originText, setOriginText] = useState({ lat: String(SOURCES[studyId].origin[1]), lon: String(SOURCES[studyId].origin[0]) });
  const mapHost = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const overlayRef = useRef<L.LayerGroup | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true); setError(''); setRoads([]); setFacilities([]); setCandidates([]); setPopulationMetrics(null); setPopulationCells([]); setSelectedClosures([]); setCandidateSearch(''); setFacilitySearch(''); setFacilityFilter('all'); setConditionPreset('localized'); setAutoScenarioApplied(false);
    const source = SOURCES[studyId];
    async function load() {
      try {
        const paths = [source.roads, source.facilities, source.stable, source.sensitive, source.priority, source.population];
        const responses = await Promise.all(paths.map((path) => fetch(RAW + path)));
        const populationCellsResponse = await fetch(RAW + source.populationCells);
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
        const populationCellData = populationCellsResponse.ok
          ? await populationCellsResponse.json() as PopulationCellDataset
          : null;
        const edgeList = parseRoadFeatures(roadData.features ?? []);
        const facilityList = parseFacilityFeatures(facilityData.features ?? []);
        const candidateMap = new Map<string, Candidate>();
        for (const [data, stable] of [[stableData, true], [sensitiveData, false]] as [Collection, boolean][]) {
          for (const feature of data.features ?? []) {
            const p = feature.properties ?? {};
            const edge = resolveExposureRoadEdge(p, edgeList);
            if (!edge) continue;
            const key = edge.key;
            const exposure = Number(p.intersect_length_m ?? p.length_inside_m ?? p.length ?? 0);
            const existing = candidateMap.get(key);
            candidateMap.set(key, { key, endpointKey: edge.endpointKey, wayId: edge.wayId, label: String(p.name ?? p.highway ?? 'Mapped road link'), exposure: Math.max(exposure, existing?.exposure ?? 0), highway: String(p.highway ?? edge.highway), stable: stable || Boolean(existing?.stable) });
          }
        }
        const allCandidates = Array.from(candidateMap.values());
        const stableCandidates = allCandidates.filter((item) => item.stable).sort((a, b) => b.exposure - a.exposure).slice(0, 15);
        const sensitiveCandidates = allCandidates.filter((item) => !item.stable).sort((a, b) => b.exposure - a.exposure).slice(0, 15);
        const priorityRecords = (priorityData.candidates ?? []) as RankedCandidate[];
        const resolvedPriority = priorityRecords.map((record) => {
          const edge = resolveRankedCandidateEdge(record, edgeList);
          return edge ? candidateMap.get(edge.key) : undefined;
        }).filter((item): item is Candidate => Boolean(item));
        const candidateList = resolvedPriority.length
          ? resolvedPriority
          : [...stableCandidates, ...sensitiveCandidates];
        if (cancelled) return;
        setRoads(edgeList); setFacilities(facilityList); setCandidates(candidateList); setPopulationMetrics(populationData);
        setPopulationCells(populationCellData?.study_area_id === studyId ? populationCellData.cells : []);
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
    setWaterDepthMm(0);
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
    setSelectedClosures(selectFloodConditionCandidateKeys(candidateImpacts, 'localized'));
    setConditionPreset('localized');
    setAutoScenarioApplied(true);
  }, [loading, error, autoScenarioApplied, candidateImpacts]);

  const candidateResults = useMemo(() => filterCandidateLinks(candidateImpacts, candidateSearch), [candidateImpacts, candidateSearch]);

  const closures = useMemo(() => new Set(selectedClosures), [selectedClosures]);
  const disruptedDistanceMap = useMemo(() => {
    if (!roads.length || !snappedOrigin.node) return new Map<string, number>();
    return shortestDistances(graph, snappedOrigin.node, closures);
  }, [roads, graph, closures, snappedOrigin.node]);
  const populationBaselineDistances = useMemo(() => nearestFacilityDistances(graph, routedFacilities, new Set()), [graph, routedFacilities]);
  const populationDisruptedDistances = useMemo(() => nearestFacilityDistances(graph, routedFacilities, closures), [graph, routedFacilities, closures]);
  const dynamicPopulationMetrics = useMemo(() => calculatePopulationScenario(populationCells, populationBaselineDistances, populationDisruptedDistances), [populationCells, populationBaselineDistances, populationDisruptedDistances]);
  const selected = routedFacilities.find((facility) => facility.id === selectedFacility) ?? routedFacilities[0];
  // Selected flow-corridor links receive an explicitly hypothetical standing-water
  // depth. No rainfall-to-depth conversion is implied by this control.
  const depthByEdge = useMemo(
    () => new Map(selectedClosures.map((key) => [key, waterDepthMm] as const)),
    [selectedClosures, waterDepthMm],
  );
  const baselineTravelTimeMap = useMemo(
    () => snappedOrigin.node ? shortestTravelTimes(graph, snappedOrigin.node, new Map()) : new Map<string, number>(),
    [graph, snappedOrigin.node],
  );
  const depthTravelTimeMap = useMemo(
    () => snappedOrigin.node ? shortestTravelTimes(graph, snappedOrigin.node, depthByEdge) : new Map<string, number>(),
    [graph, snappedOrigin.node, depthByEdge],
  );
  const selectedBaselineTime = useMemo(
    () => selected && snappedOrigin.node ? shortestTimePath(graph, snappedOrigin.node, selected.node, new Map()) : null,
    [selected?.node, graph, snappedOrigin.node],
  );
  const selectedDepthRoute = useMemo(
    () => selected && snappedOrigin.node ? shortestTimePath(graph, snappedOrigin.node, selected.node, depthByEdge) : null,
    [selected?.node, graph, snappedOrigin.node, depthByEdge],
  );
  const depthImpacts = useMemo(() => selectedClosures.map((key) => {
    const road = roads.find((item) => item.key === key);
    return road ? { key, label: road.name, ...speedAtStandingWaterDepth(waterDepthMm, road.speed) } : null;
  }).filter((item): item is NonNullable<typeof item> => item !== null), [selectedClosures, roads, waterDepthMm]);
  const depthSlowedCount = depthImpacts.filter((item) => item.passability === 'slowed').length;
  const depthImpassableCount = depthImpacts.filter((item) => item.passability === 'impassable').length;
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
    const baselineMinutes = baselineTravelTimeMap.get(facility.node);
    const depthMinutes = depthTravelTimeMap.get(facility.node);
    return { facility, beforeDistance, afterDistance, delta: beforeDistance !== undefined && afterDistance !== undefined ? afterDistance - beforeDistance : null, baselineMinutes, depthMinutes, timeDeltaMinutes: baselineMinutes !== undefined && depthMinutes !== undefined ? depthMinutes - baselineMinutes : null };
  }).sort((a, b) => {
    const impact = (row: { beforeDistance: number | undefined; afterDistance: number | undefined; delta: number | null }) => row.beforeDistance !== undefined && row.afterDistance === undefined ? Number.POSITIVE_INFINITY : row.delta ?? -1;
    return impact(b) - impact(a);
  });
  const visibleMatrix = useMemo(() => filterFacilityImpactRows(matrix, facilitySearch, facilityFilter), [matrix, facilitySearch, facilityFilter]);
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

  const toggleClosure = (key: string) => {
    setConditionPreset('manual');
    setSelectedClosures((current) => current.includes(key) ? current.filter((item) => item !== key) : [...current, key]);
  };
  const applyConditionPreset = (preset: Exclude<FloodConditionPreset, 'manual'>) => {
    setConditionPreset(preset);
    setSelectedClosures(selectFloodConditionCandidateKeys(candidateImpacts, preset));
  };
  const conditionLabel: Record<FloodConditionPreset, string> = {
    baseline: 'Baseline / no disruption', localized: 'Localized runoff stress', moderate: 'Moderate runoff stress', high: 'Widespread runoff stress', manual: 'Manual link selection',
  };
  const exportRows: FacilityImpactExportRow[] = matrix.map((row) => ({
    id: row.facility.id, name: row.facility.name, category: row.facility.category,
    baselineDistanceM: row.beforeDistance === undefined ? null : row.beforeDistance + row.facility.snapMetres + snappedOrigin.distance,
    disruptedDistanceM: row.afterDistance === undefined ? null : row.afterDistance + row.facility.snapMetres + snappedOrigin.distance,
    deltaM: row.beforeDistance !== undefined && row.afterDistance !== undefined ? row.afterDistance - row.beforeDistance : null,
    snapOffsetM: row.facility.snapMetres,
    baselineTravelTimeMinutes: row.baselineMinutes ?? null,
    depthAdjustedTravelTimeMinutes: row.depthMinutes ?? null,
    travelTimeDeltaMinutes: row.timeDeltaMinutes ?? null,
    impact: row.beforeDistance === undefined ? 'NO BASELINE' : row.afterDistance === undefined ? 'DISCONNECTED' : (row.delta ?? 0) > 5 ? 'DETOUR' : 'NO CHANGE',
  }));
  const scenarioReport: ScenarioExport = {
    schemaVersion: 4, generatedAt: new Date().toISOString(),
    studyArea: { id: studyId, name: studyName },
    origin: { longitude: origin[0], latitude: origin[1], roadSnapOffsetM: snappedOrigin.distance },
    depthScenario: {
      modelId: DEPTH_SPEED_MODEL.id,
      citation: DEPTH_SPEED_MODEL.citation,
      doi: DEPTH_SPEED_MODEL.doi,
      equation: DEPTH_SPEED_MODEL.equation,
      assumedStandingWaterDepthMm: waterDepthMm,
      selectedExposedLinkCount: depthImpacts.length,
      slowedLinkCount: depthSlowedCount,
      impassableLinkCount: depthImpassableCount,
      depthSource: 'scenario_assumption',
      localCalibrationStatus: 'not-calibrated',
      flowVelocityStatus: 'not-modelled',
      interpretation: 'The user-selected standing-water depth is applied uniformly to selected terrain-flow exposure candidates as a hypothetical stress test. Rainfall is not converted to depth. The published light-vehicle depth-speed function is transferred without local calibration; flow velocity, vehicle class differences and authority decisions are not modelled.',
    },
    interventionRankingRule: 'Selected links are ranked lexicographically by newly disconnected facility count (descending), aggregate additional network distance (descending), then terrain-flow exposure overlap length (descending). This is a screening rank, not a weighted risk or cost-benefit score; single-link stress results are independent and non-additive.',
    scenario: { type: conditionPreset === 'manual' ? 'hypothetical-road-closure' : 'flood-stress-screening', conditionPreset, conditionLabel: conditionLabel[conditionPreset], selectionRule: conditionPreset === 'manual' ? 'Operator-selected road links; each selected link is hypothetically removed from the directed road graph.' : FLOOD_CONDITION_RULES[conditionPreset], candidateCounts: { stable: candidateImpacts.filter((item) => item.stable).length, sensitivity: candidateImpacts.filter((item) => !item.stable).length, selected: selectedClosures.length }, closureLinkKeys: [...selectedClosures], selectedClosureCount: selectedClosures.length, disconnectedFacilityCount: impacted, detouredFacilityCount: detoured, facilityCount: matrix.length, interpretation: 'The selected condition is a relative terrain-flow exposure screening stress test. It does not represent measured flood depth, hydraulic inundation, or observed road closures.' },
    ...(populationMetrics ? { populationReference: { year: populationMetrics.population_year, source: populationMetrics.population_source, estimatedStudyPopulation: populationMetrics.population_estimate_exact_boundary, newlyUnreachablePopulation: populationMetrics.population_newly_unreachable_under_hypothetical_closure, referenceClosureWayId: populationMetrics.closure_way_id, activeScenario: dynamicPopulationMetrics, note: populationCells.length ? 'Population metrics recalculated for the active selected road closures.' : 'Per-cell WorldPop data has not yet been generated; only the precomputed reference remains available.' } } : {}),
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
  const depthRouteLine = routeGeometry(selectedDepthRoute as Route);
  const routeLine = routeGeometry(selectedDisrupted);
  const baseLine = routeGeometry(selectedBaseline);
  useEffect(() => {
    if (loading || error || !mapHost.current || mapRef.current) return;
    const map = L.map(mapHost.current, { zoomControl: true, preferCanvas: true, zoomAnimation: false, fadeAnimation: false, markerZoomAnimation: false }).setView([origin[1], origin[0]], 14);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19, attribution: '&copy; OpenStreetMap contributors' }).addTo(map);
    mapRef.current = map;
    overlayRef.current = L.layerGroup().addTo(map);
    const resize = window.setTimeout(() => map.invalidateSize(), 120);
    return () => {
      window.clearTimeout(resize);
      // Prevent a delayed Leaflet transition callback after React detaches the host.
      map.stop();
      map.off();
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
    roads.filter((edge) => depthByEdge.has(edge.key)).forEach((edge) => draw(edge.coords, '#c69a54', 4, '3 4'));
    roads.filter((edge) => closures.has(edge.key)).forEach((edge) => draw(edge.coords, '#e8a63d', 5, '7 6'));
    draw(baseLine, '#55b8dc', 4);
    if (selectedClosures.length) draw(routeLine, '#ef6b5f', 5);
    if (selectedClosures.length) draw(depthRouteLine, '#a779d4', 6);
    L.circleMarker([origin[1], origin[0]], { radius: 7, color: '#10251c', weight: 2, fillColor: '#4cc38a', fillOpacity: 1 }).bindTooltip('Trip origin').addTo(overlay);
    routedFacilities.forEach((facility) => L.circleMarker([facility.point[1], facility.point[0]], { radius: 4, color: '#dce8ef', weight: 1, fillColor: '#526a7a', fillOpacity: 0.9 }).bindTooltip(facility.name).addTo(overlay));
    if (bounds.isValid()) map.fitBounds(bounds.pad(0.12), { maxZoom: 16 });
    else map.setView([origin[1], origin[0]], 14);
  }, [loading, error, roads, closures, depthByEdge, baseLine, routeLine, depthRouteLine, routedFacilities, origin]);


  const unknownDirectionRoadCount = roads.filter((edge) => edge.directionalityUnknown).length;
  const routableRoadCount = roads.length - unknownDirectionRoadCount;

  return (
    <section className="network-analysis" aria-label="Road network disruption analysis">
      <header className="network-head">
        <div><p className="ops-eyebrow">R-ACCESS / NETWORK ANALYSIS</p><h2>Disruption & essential-service access</h2><p>{studyName} · Browser-side graph analysis using committed OSM road and facility data</p></div>
        <span className="network-status">{loading ? 'LOADING NETWORK' : error ? 'DATA ERROR' : `${routableRoadCount.toLocaleString()} ROUTABLE LINKS${unknownDirectionRoadCount ? ` · ${unknownDirectionRoadCount.toLocaleString()} DIRECTION-UNKNOWN EXCLUDED` : ''}`}</span>
      </header>
      <div className="network-disclaimer">SCENARIO MODEL · Road closures are hypothetical. Flow-corridor intersections indicate screening candidates, not confirmed floodwater or live road conditions. Estimated travel times use parseable OSM maxspeed tags or indicative road-class defaults, not measured traffic.</div>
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
            <div className="network-condition-controls" aria-label="Flood condition screening scenarios">
              <strong>FLOOD-CONDITION STRESS TEST</strong>
              <p>These presets progressively apply road-link removal rules to mapped flow-corridor intersections. They are relative exposure scenarios, not calibrated water depths or observed flood extents.</p>
              <div className="network-condition-buttons">
                <button type="button" aria-pressed={conditionPreset === 'baseline'} onClick={() => applyConditionPreset('baseline')}>Baseline</button>
                <button type="button" aria-pressed={conditionPreset === 'localized'} onClick={() => applyConditionPreset('localized')}>Lower stress</button>
                <button type="button" aria-pressed={conditionPreset === 'moderate'} onClick={() => applyConditionPreset('moderate')}>Moderate stress</button>
                <button type="button" aria-pressed={conditionPreset === 'high'} onClick={() => applyConditionPreset('high')}>High stress</button>
              </div>
              <p className="network-condition-rule" role="status"><b>{conditionLabel[conditionPreset]}</b> · {conditionPreset === 'manual' ? 'Selected links are the exposed candidates for this scenario.' : FLOOD_CONDITION_RULES[conditionPreset]} {selectedClosures.length} link(s) currently selected.</p>
            </div>
            <div className="network-depth-controls" aria-label="Standing water depth scenario">
              <strong>CONTINUOUS DEPTH–SPEED SCENARIO</strong>
              <label htmlFor="standing-water-depth">Assumed standing-water depth on selected links <b>{waterDepthMm} mm</b></label>
              <input id="standing-water-depth" aria-label="Assumed standing-water depth" type="range" min="0" max="300" step="10" value={waterDepthMm} onChange={(event) => setWaterDepthMm(Number(event.target.value))} />
              <div className="network-depth-scale"><span>0 mm · no depth penalty</span><span>300 mm · impassable screening limit</span></div>
              <p>Only the selected flow-exposure road links receive this assumed depth. Their speeds are recalculated using the published Pregnolato et al. (2017) standing-water curve; Dijkstra then selects the minimum-time route. This is not a measured depth or rainfall-to-flood conversion.</p>
              <small>{depthSlowedCount} selected link(s) slowed · {depthImpassableCount} screened impassable · flow velocity not modelled · local calibration pending.</small>
            </div>
            <label className="network-candidate-search">
              <span>Find a screened road link</span>
              <input type="search" aria-label="Search exposed road links" placeholder="Road name, class, OSM way ID or node pair" value={candidateSearch} onChange={(event) => setCandidateSearch(event.target.value)} />
              <small>{candidateResults.length.toLocaleString()} matching screened links · {candidateImpacts.length.toLocaleString()} total candidates. Search results include source OSM way IDs.</small>
            </label>
            <div className="network-candidate-list" aria-label="Screened road links available for scenario selection">
              {candidateResults.slice(0, candidateSearch.trim() ? 40 : 12).map((candidate) => <label key={candidate.key}>
                <input type="checkbox" checked={selectedClosures.includes(candidate.key)} onChange={() => toggleClosure(candidate.key)} />
                <span><b>{candidate.label}</b><small>{candidate.highway} · OSM way {candidate.wayId} · {Math.round(candidate.exposure)} m overlap · {candidate.disconnected} facilities disconnected · {formatKm(candidate.extra)} aggregate detour · {candidate.stable ? 'stable flow' : 'sensitivity'}</small></span>
              </label>)}
              {candidateResults.length === 0 && <p className="network-muted">No screened road links match this search. Try a road class, OSM way ID or endpoint node.</p>}
              {candidateResults.length > (candidateSearch.trim() ? 40 : 12) && <p className="network-muted">Showing the first {candidateSearch.trim() ? 40 : 12} ranked matches. Refine the search to narrow the list.</p>}
            </div>
            <button type="button" className="network-clear" onClick={() => applyConditionPreset('baseline')} disabled={!selectedClosures.length}>Clear simulated closures</button>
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
          <div className="network-card-title"><div><span>POPULATION-WEIGHTED HEALTHCARE ACCESS · {populationMetrics.population_year}</span><h3>Active scenario population impact</h3></div><small>WorldPop model · 100 m cells</small></div>
          {populationCells.length ? <p className="network-muted">Live recalculation from {dynamicPopulationMetrics.cellCount.toLocaleString()} boundary-weighted population cells against the currently selected road closures and mapped healthcare network.</p> : <p className="network-muted">Per-cell WorldPop weights and road-node assignments are not yet published for this study area. Showing the committed reference result until the reproducible data build publishes them.</p>}
          <div className="network-kpis network-population-kpis">
            <div><span>ESTIMATED STUDY POPULATION</span><strong>{Math.round(dynamicPopulationMetrics.total || populationMetrics.population_estimate_exact_boundary).toLocaleString()}</strong></div>
            <div><span>POPULATION WITH BASELINE ROUTE</span><strong>{Math.round(populationCells.length ? dynamicPopulationMetrics.baselineReachable : populationMetrics.population_with_baseline_route).toLocaleString()}</strong><small>{((populationCells.length ? dynamicPopulationMetrics.baselineReachable : populationMetrics.population_with_baseline_route) / populationMetrics.population_estimate_exact_boundary * 100).toFixed(1)}% of modelled study population</small></div>
            <div><span>NEWLY UNREACHABLE IN ACTIVE SCENARIO</span><strong>{Math.round(populationCells.length ? dynamicPopulationMetrics.newlyUnreachable : populationMetrics.population_newly_unreachable_under_hypothetical_closure).toLocaleString()}</strong></div>
            <div><span>BASELINE UNREACHABLE</span><strong>{Math.round(populationCells.length ? dynamicPopulationMetrics.total - dynamicPopulationMetrics.baselineReachable : populationMetrics.baseline_unreachable_population).toLocaleString()}</strong></div>
          </div>
          <div className="network-route-stats">
            <div><small>WEIGHTED MEAN NETWORK DISTANCE · BASELINE</small><b>{formatKm(dynamicPopulationMetrics.meanBaseline ?? populationMetrics.population_weighted_mean_nearest_healthcare_distance_baseline_m)}</b></div>
            <div><small>WEIGHTED MEAN NETWORK DISTANCE · ACTIVE CLOSURES</small><b>{formatKm(dynamicPopulationMetrics.meanClosure ?? populationMetrics.population_weighted_mean_nearest_healthcare_distance_closure_m)}</b></div>
            <div><small>POPULATION-WEIGHTED MEAN DETOUR</small><b>{formatKm(dynamicPopulationMetrics.meanDetour ?? populationMetrics.population_weighted_mean_detour_m)}</b></div>
          </div>
          <p className="network-route-note">{populationCells.length ? Math.round(dynamicPopulationMetrics.longerRoute).toLocaleString() + ' people have a longer nearest-healthcare route in the active scenario' : 'Reference closure: OSM way ' + populationMetrics.closure_way_id} · population-weighted P90 road snap: {Math.round(populationMetrics.population_weighted_p90_nearest_road_snap_m)} m · maximum cell snap: {Math.round(populationMetrics.maximum_population_cell_snap_distance_m)} m.</p>
          <details className="details"><summary>Population model and interpretation limits</summary><p>{populationMetrics.interpretation}</p><ul>{populationMetrics.limitations.map((limitation) => <li key={limitation}>{limitation}</li>)}</ul></details>
          <p className="network-method">Source: {populationMetrics.population_source}. Population is modelled and boundary-weighted, not a census count. Distances are network distances, not travel times; this precomputed closure is hypothetical, not an observed flood impact.</p>
        </article>}
        <CriticalityPanel studyId={studyId} onSelectLink={toggleClosure} />
        <EvidenceValidationPanel studyId={studyId} />
        <div className="network-route-grid">
          <article className="network-card">
            <div className="network-card-title"><div><span>ROUTE COMPARISON</span><h3>Baseline vs disrupted access</h3></div><select aria-label="Facility destination" value={selected?.id ?? ''} onChange={(event) => setSelectedFacility(event.target.value)}>{facilities.map((facility) => <option key={facility.id} value={facility.id}>{facility.name}</option>)}</select></div>
            {selected && <div className="network-route-stats">
              <div><small>BASELINE DISTANCE</small><b>{selectedBaseline ? formatKm(selectedBaseline.distance + selected.snapMetres + snappedOrigin.distance) : 'Unreachable'}</b><small>{selectedBaseline ? Math.round(selectedBaseline.minutes) + ' min indicative' : 'No connected route'}</small></div>
              <div><small>DISRUPTED DISTANCE</small><b>{selectedDisrupted ? formatKm(selectedDisrupted.distance + selected.snapMetres + snappedOrigin.distance) : 'UNREACHABLE'}</b><small>{selectedDisrupted ? Math.round(selectedDisrupted.minutes) + ' min indicative' : 'No route after closures'}</small></div>
              <div><small>ACCESS IMPACT</small><b>{selectedBaseline && selectedDisrupted ? (selectedDisrupted.distance - selectedBaseline.distance > 0 ? '+' + formatKm(selectedDisrupted.distance - selectedBaseline.distance) : 'No detour') : selectedBaseline ? 'Disconnected' : 'No baseline'}</b><small>Network distance change</small></div>
            </div>}
            {selected && <div className="network-depth-result" aria-label="Depth-adjusted travel time comparison">
              <strong>DEPTH-ADJUSTED FASTEST ROUTE</strong>
              <div className="network-route-stats">
                <div><small>BASELINE MINIMUM TRAVEL TIME</small><b>{selectedBaselineTime ? selectedBaselineTime.minutes.toFixed(1) + ' min' : 'Unreachable'}</b></div>
                <div><small>DEPTH-ADJUSTED MINIMUM TIME</small><b>{selectedDepthRoute ? selectedDepthRoute.minutes.toFixed(1) + ' min' : 'IMPASSABLE'}</b></div>
                <div><small>TIME CHANGE</small><b>{selectedBaselineTime && selectedDepthRoute ? '+' + Math.max(0, selectedDepthRoute.minutes - selectedBaselineTime.minutes).toFixed(1) + ' min' : selectedBaselineTime ? 'No passable route' : 'No baseline'}</b></div>
              </div>
              <small>Shortest-time route may differ from shortest-distance route. Indicative speeds only; no live traffic.</small>
            </div>}
            <div className="network-route-legend"><span><i className="network-line-base" /> Baseline shortest-distance path</span><span><i className="network-line-alt" /> Binary-closure distance path</span><span><i style={{ background: '#a779d4' }} /> Depth-adjusted fastest path</span><span><i style={{ background: '#c69a54' }} /> Links assigned scenario depth</span></div>
            <div className="network-route-note">Route node count: {baseLine.length} baseline / {routeLine.length} disrupted · blue = baseline distance, red = binary-closure distance, purple = depth-adjusted fastest path, ochre dashed = links assigned the scenario depth.</div>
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
            {rankedInterventions.length ? <><p className="network-muted">Deterministic priority order: newly disconnected facilities first, then aggregate additional network distance, then terrain-flow overlap length. This is a lexicographic screening rank, not a calibrated flood-risk or cost-benefit score; single-link stress tests are independent and their impacts are not additive.</p><ol className="network-priority">{rankedInterventions.map((item, index) => <li key={item.key}><b>{index + 1}. {item.label ?? 'Road link'}</b><span>{item.disconnected} facilities disconnected · {formatKm(item.extra)} aggregate detour</span><small>{interventionRecommendation(item.disconnected, item.extra)}</small></li>)}</ol></> : <p className="network-muted">Select exposure-screened links to calculate individual and combined-scenario accessibility impacts.</p>}
          </article>
        </div>
        <article className="network-card network-matrix">
          <div className="network-card-title"><div><span>FACILITY ACCESSIBILITY IMPACT MATRIX</span><h3>Reachability before and after disruption</h3></div><small>{visibleMatrix.length} shown · {matrix.length} facilities · healthcare points</small></div>
          <div className="network-matrix-controls">
            <input type="search" aria-label="Search facilities" placeholder="Facility name, category or OSM ID" value={facilitySearch} onChange={(event) => setFacilitySearch(event.target.value)} />
            <select aria-label="Filter facility impacts" value={facilityFilter} onChange={(event) => setFacilityFilter(event.target.value as FacilityImpactFilter)}>
              <option value="all">All facilities</option>
              <option value="impacted">Detours or disconnected</option>
              <option value="disconnected">Disconnected only</option>
            </select>
          </div>
          <div className="network-table-wrap"><table><thead><tr><th>Facility</th><th>Category</th><th>Baseline</th><th>Disrupted</th><th>Distance change</th><th>Baseline time</th><th>Depth-adjusted time</th><th>Time change</th><th>Road snap offset</th><th>Impact</th></tr></thead><tbody>
            {visibleMatrix.map((row) => <tr key={row.facility.id}><td>{row.facility.name}</td><td>{row.facility.category}</td><td>{row.beforeDistance !== undefined ? formatKm(row.beforeDistance + row.facility.snapMetres + snappedOrigin.distance) : '—'}</td><td>{row.afterDistance !== undefined ? formatKm(row.afterDistance + row.facility.snapMetres + snappedOrigin.distance) : '—'}</td><td>{row.delta === null ? '—' : row.delta > 5 ? '+' + formatKm(row.delta) : '0.00 km'}</td><td>{row.baselineMinutes === undefined ? '—' : row.baselineMinutes.toFixed(1) + ' min'}</td><td>{row.depthMinutes === undefined ? '—' : row.depthMinutes.toFixed(1) + ' min'}</td><td>{row.timeDeltaMinutes === null ? '—' : row.timeDeltaMinutes > 0.05 ? '+' + row.timeDeltaMinutes.toFixed(1) + ' min' : '0.0 min'}</td><td>{Math.round(row.facility.snapMetres)} m{row.facility.snapMetres > 250 ? ' · verify' : ''}</td><td><span data-impact={row.beforeDistance === undefined ? 'unknown' : row.afterDistance === undefined ? 'critical' : (row.delta ?? 0) > 5 ? 'detour' : 'stable'}>{row.beforeDistance === undefined ? 'NO BASELINE' : row.afterDistance === undefined ? 'DISCONNECTED' : (row.delta ?? 0) > 5 ? 'DETOUR' : 'NO CHANGE'}</span></td></tr>)}
          </tbody></table></div>
        </article>
        <p className="network-method">Method: OSM road segments retain unique source-feature identities; selected closures remove only the matching source road segment. Condition presets use overlap-ranked intersections with stable and conditioning-sensitive terrain-flow corridors; depth-aware speeds use the cited Pregnolato et al. (2017) literature curve, transferred without local calibration. The selected depth is a user-defined scenario assumption, not measured water. Flow velocity and rainfall-to-depth hydrology are not modelled. Population cells are boundary-weighted WorldPop estimates snapped to their nearest road node by the reproducible data build; nearest-healthcare network distances are recalculated for the active closure set. This remains a hypothetical network stress test, not an observed flood impact.</p>
      </>}
    </section>
  );
}
