/**
 * Evidence-bounded standing-water impact on road travel.
 *
 * The depth-speed curve is transferred from Pregnolato et al. (2017), not
 * locally calibrated for Savar or Bhayli. It describes stationary water and
 * light-vehicle safe operating speed; it is not a hydraulic model or a
 * universal vehicle-safety threshold.
 */
export const DEPTH_SPEED_MODEL = {
  id: 'pregnolato-2017',
  citation: 'Pregnolato et al. (2017), Transportation Research Part D 55, 67–81',
  doi: '10.1016/j.trd.2017.06.020',
  equation: 'v(w) = 0.0009 w² − 0.5529 w + 86.9448',
  depthUnit: 'mm',
  speedUnit: 'km/h',
  impassableDepthMm: 300,
  calibrationStatus: 'transferred-literature-function-not-locally-calibrated',
} as const;

export type Passability = 'unaffected' | 'slowed' | 'impassable' | 'unknown';
export type RoadDepthImpact = {
  depthMm: number;
  freeFlowSpeedKmh: number;
  modelSpeedKmh: number;
  speedReductionPct: number;
  passability: Passability;
  modelId: string;
  flowVelocityStatus: 'not-modelled';
  interpretation: string;
};

export function speedAtStandingWaterDepth(
  depthMm: number,
  freeFlowSpeedKmh: number,
): RoadDepthImpact {
  if (!Number.isFinite(depthMm) || depthMm < 0) {
    throw new RangeError('Standing-water depth must be a finite non-negative millimetre value.');
  }
  if (!Number.isFinite(freeFlowSpeedKmh) || freeFlowSpeedKmh <= 0) {
    throw new RangeError('Free-flow road speed must be a finite positive km/h value.');
  }
  if (depthMm >= DEPTH_SPEED_MODEL.impassableDepthMm) {
    return {
      depthMm,
      freeFlowSpeedKmh,
      modelSpeedKmh: 0,
      speedReductionPct: 100,
      passability: 'impassable',
      modelId: DEPTH_SPEED_MODEL.id,
      flowVelocityStatus: 'not-modelled',
      interpretation: 'The transferred literature curve reaches its stated 0.30 m screening limit; treat as impassable in this light-vehicle screening model, not as an authority-issued closure.',
    };
  }
  const curveSpeed = Math.max(0, 0.0009 * depthMm ** 2 - 0.5529 * depthMm + 86.9448);
  const modelSpeedKmh = Math.min(freeFlowSpeedKmh, curveSpeed);
  const speedReductionPct = Math.max(0, (1 - modelSpeedKmh / freeFlowSpeedKmh) * 100);
  return {
    depthMm,
    freeFlowSpeedKmh,
    modelSpeedKmh,
    speedReductionPct,
    passability: speedReductionPct > 0.5 ? 'slowed' : 'unaffected',
    modelId: DEPTH_SPEED_MODEL.id,
    flowVelocityStatus: 'not-modelled',
    interpretation: 'Standing-water speed reduction transferred from published literature; local vehicle mix, road crossfall, current velocity and authority restrictions are not calibrated.',
  };
}

export type TravelEdge = {
  key: string;
  u: string;
  v: string;
  length: number;
  speed: number;
};

export function edgeTravelTimeMinutes(edge: TravelEdge, depthByEdge: ReadonlyMap<string, number>): number {
  if (!Number.isFinite(edge.length) || edge.length <= 0) {
    throw new RangeError("Road-edge length must be a finite positive metre value.");
  }
  if (!Number.isFinite(edge.speed) || edge.speed <= 0) {
    throw new RangeError("Road-edge free-flow speed must be a finite positive km/h value.");
  }
  const depth = depthByEdge.get(edge.key);
  const speed = depth === undefined
    ? edge.speed
    : speedAtStandingWaterDepth(depth, edge.speed).modelSpeedKmh;
  if (speed <= 0) return Number.POSITIVE_INFINITY;
  return edge.length / 1000 / speed * 60;
}

type HeapItem = { node: string; minutes: number };
function heapPush(heap: HeapItem[], item: HeapItem) {
  heap.push(item);
  let i = heap.length - 1;
  while (i > 0) {
    const p = Math.floor((i - 1) / 2);
    if (heap[p].minutes <= heap[i].minutes) break;
    [heap[p], heap[i]] = [heap[i], heap[p]];
    i = p;
  }
}
function heapPop(heap: HeapItem[]): HeapItem | undefined {
  const first = heap[0], last = heap.pop();
  if (heap.length && last) {
    heap[0] = last;
    let i = 0;
    while (true) {
      const left = i * 2 + 1, right = left + 1;
      let smallest = i;
      if (left < heap.length && heap[left].minutes < heap[smallest].minutes) smallest = left;
      if (right < heap.length && heap[right].minutes < heap[smallest].minutes) smallest = right;
      if (smallest === i) break;
      [heap[i], heap[smallest]] = [heap[smallest], heap[i]];
      i = smallest;
    }
  }
  return first;
}

/** Multi-destination Dijkstra using depth-adjusted edge travel times. */
export function shortestTravelTimes(
  adjacency: ReadonlyMap<string, TravelEdge[]>,
  start: string,
  depthByEdge: ReadonlyMap<string, number>,
): Map<string, number> {
  const distances = new Map<string, number>([[start, 0]]);
  const heap: HeapItem[] = [];
  heapPush(heap, { node: start, minutes: 0 });
  while (heap.length) {
    const current = heapPop(heap);
    if (!current || current.minutes !== distances.get(current.node)) continue;
    for (const edge of adjacency.get(current.node) ?? []) {
      const cost = edgeTravelTimeMinutes(edge, depthByEdge);
      if (!Number.isFinite(cost)) continue;
      const nextMinutes = current.minutes + cost;
      if (nextMinutes < (distances.get(edge.v) ?? Number.POSITIVE_INFINITY)) {
        distances.set(edge.v, nextMinutes);
        heapPush(heap, { node: edge.v, minutes: nextMinutes });
      }
    }
  }
  return distances;
}

export type TimeRoute<T extends TravelEdge = TravelEdge> = {
  minutes: number;
  distance: number;
  nodes: string[];
  edges: T[];
} | null;

/** Shortest-time route; may differ from the shortest-distance route. */
export function shortestTimePath<T extends TravelEdge>(
  adjacency: ReadonlyMap<string, T[]>,
  start: string,
  end: string,
  depthByEdge: ReadonlyMap<string, number>,
): TimeRoute<T> {
  if (!start || !end) return null;
  const distances = new Map<string, number>([[start, 0]]);
  const previous = new Map<string, { node: string; edge: T }>();
  const heap: HeapItem[] = [];
  heapPush(heap, { node: start, minutes: 0 });
  while (heap.length) {
    const current = heapPop(heap);
    if (!current || current.minutes !== distances.get(current.node)) continue;
    if (current.node === end) break;
    for (const edge of adjacency.get(current.node) ?? []) {
      const cost = edgeTravelTimeMinutes(edge, depthByEdge);
      if (!Number.isFinite(cost)) continue;
      const nextMinutes = current.minutes + cost;
      if (nextMinutes < (distances.get(edge.v) ?? Number.POSITIVE_INFINITY)) {
        distances.set(edge.v, nextMinutes);
        previous.set(edge.v, { node: current.node, edge });
        heapPush(heap, { node: edge.v, minutes: nextMinutes });
      }
    }
  }
  const minutes = distances.get(end);
  if (minutes === undefined) return null;
  const nodes = [end];
  let cursor = end;
  while (cursor !== start) {
    const step = previous.get(cursor);
    if (!step) return null;
    cursor = step.node;
    nodes.push(cursor);
  }
  nodes.reverse();
  const edges = nodes.slice(1).map((node) => previous.get(node)!.edge);
  return { minutes, distance: edges.reduce((sum, edge) => sum + edge.length, 0), nodes, edges };
}
