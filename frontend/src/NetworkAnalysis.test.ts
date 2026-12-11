import { describe, expect, it } from 'vitest';
import { buildSnappedGraph, calculatePopulationScenario, filterCandidateLinks, filterFacilityImpactRows, nearestFacilityDistances, normalizeOsmRoadDirection, parseMaxspeedKmh, parseRoadFeatures, parseFacilityFeatures, resolveRankedCandidateEdge, routeGeometry, selectFloodConditionCandidateKeys, shortestDistances, shortestPath, type Edge } from './NetworkAnalysis';

function edge(u: string, v: string, length: number, key: string): Edge {
  return { id: key, u, v, length, key, endpointKey: [u, v].sort().join('|'), wayId: key, osmType: 'way', onewayTag: '', coords: [], highway: 'residential', name: key, speed: 20, oneway: false };
}

describe('road-network shortest path', () => {
  it('selects the lowest-distance route and reconstructs its nodes', () => {
    const ab = edge('A', 'B', 2, 'AB');
    const ba = { ...ab, u: 'B', v: 'A' };
    const bd = edge('B', 'D', 2, 'BD');
    const db = { ...bd, u: 'D', v: 'B' };
    const ac = edge('A', 'C', 5, 'AC');
    const ca = { ...ac, u: 'C', v: 'A' };
    const cd = edge('C', 'D', 1, 'CD');
    const dc = { ...cd, u: 'D', v: 'C' };
    const graph = new Map<string, Edge[]>([
      ['A', [ab, ac]],
      ['B', [ba, bd]],
      ['C', [ca, cd]],
      ['D', [db, dc]],
    ]);
    const route = shortestPath(graph, 'A', 'D', new Set());
    expect(route?.distance).toBe(4);
    expect(route?.nodes).toEqual(['A', 'B', 'D']);
  });

  it('retains distinct OSM road features sharing the same endpoint nodes', () => {
    const roads = parseRoadFeatures([
      { type: 'Feature', properties: { id: 101, u: 'A', v: 'B', highway: 'residential', length: 100 }, geometry: { type: 'LineString', coordinates: [[0, 0], [0.01, 0]] } },
      { type: 'Feature', properties: { id: 202, u: 'A', v: 'B', highway: 'service', length: 80 }, geometry: { type: 'LineString', coordinates: [[1, 1], [1.01, 1]] } },
    ]);
    expect(roads).toHaveLength(2);
    expect(new Set(roads.map((road) => road.id)).size).toBe(2);
    expect(new Set(roads.map((road) => road.endpointKey))).toEqual(new Set(['A|B']));
    expect(new Set(roads.map((road) => road.key)).size).toBe(2);
  });


  it('closes only the selected parallel OSM road feature', () => {
    const roads = parseRoadFeatures([
      { type: 'Feature', properties: { id: 101, u: 'A', v: 'B', highway: 'residential', name: 'North road', length: 100 }, geometry: { type: 'LineString', coordinates: [[0, 0], [0.01, 0]] } },
      { type: 'Feature', properties: { id: 202, u: 'A', v: 'B', highway: 'service', name: 'South access', length: 80 }, geometry: { type: 'LineString', coordinates: [[1, 1], [1.01, 1]] } },
    ]);
    const graph = new Map<string, Edge[]>([['A', roads], ['B', roads.map((road) => ({ ...road, u: road.v, v: road.u, coords: [...road.coords].reverse() }))]]);
    const closed = shortestPath(graph, 'A', 'B', new Set([roads[0].key]));
    expect(closed?.edges).toEqual([expect.objectContaining({ wayId: '202' })]);
  });

  it('resolves a legacy ranked endpoint key only when road metadata identifies one feature', () => {
    const roads = parseRoadFeatures([
      { type: 'Feature', properties: { id: 101, u: 'A', v: 'B', highway: 'residential', name: 'North road', oneway: 'no' }, geometry: { type: 'LineString', coordinates: [[0, 0], [0.01, 0]] } },
      { type: 'Feature', properties: { id: 202, u: 'A', v: 'B', highway: 'service', name: 'South access', oneway: 'no' }, geometry: { type: 'LineString', coordinates: [[1, 1], [1.01, 1]] } },
    ]);
    expect(resolveRankedCandidateEdge({ key: 'A|B', u: 'A', v: 'B', name: 'North road', highway: 'residential', oneway: 'no' }, roads)?.wayId).toBe('101');
    expect(resolveRankedCandidateEdge({ key: 'A|B', u: 'A', v: 'B' }, roads)).toBeNull();
  });

  it('keeps virtual snap nodes separate on parallel road geometries', () => {
    const first: Edge = { ...edge('A', 'B', 1000, 'A|B'), id: 'way:101', coords: [[0, 0], [0.01, 0]] };
    const second: Edge = { ...edge('A', 'B', 1000, 'A|B'), id: 'way:202', coords: [[1, 1], [1.01, 1]] };
    const network = buildSnappedGraph([first, second], [
      { id: 'first-mid', point: [0.005, 0] },
      { id: 'second-mid', point: [1.005, 1] },
    ]);
    const firstNode = network.snapped.get('first-mid')?.node;
    const secondNode = network.snapped.get('second-mid')?.node;
    expect(firstNode).not.toBe(secondNode);
    expect(firstNode).toContain('way:101');
    expect(secondNode).toContain('way:202');
    expect(shortestPath(network.adjacency, firstNode!, secondNode!, new Set())).not.toBeNull();
  });

  it('uses the exact parallel road edge selected by Dijkstra for displayed geometry', () => {
    const longer: Edge = { ...edge('A', 'B', 100, 'long'), coords: [[0, 0], [0.01, 0]] };
    const shorter: Edge = { ...edge('A', 'B', 10, 'short'), coords: [[1, 1], [1.01, 1]] };
    const graph = new Map<string, Edge[]>([['A', [longer, shorter]]]);
    const route = shortestPath(graph, 'A', 'B', new Set());
    expect(route?.distance).toBe(10);
    expect(route?.edges).toEqual([shorter]);
    expect(routeGeometry(route)).toEqual(shorter.coords);
  });

  it('recalculates onto an alternative route when a link is closed', () => {
    const ab = edge('A', 'B', 2, 'AB');
    const ba = { ...ab, u: 'B', v: 'A' };
    const bd = edge('B', 'D', 2, 'BD');
    const db = { ...bd, u: 'D', v: 'B' };
    const ac = edge('A', 'C', 5, 'AC');
    const ca = { ...ac, u: 'C', v: 'A' };
    const cd = edge('C', 'D', 1, 'CD');
    const dc = { ...cd, u: 'D', v: 'C' };
    const graph = new Map<string, Edge[]>([
      ['A', [ab, ac]],
      ['B', [ba, bd]],
      ['C', [ca, cd]],
      ['D', [db, dc]],
    ]);
    const route = shortestPath(graph, 'A', 'D', new Set(['AB']));
    expect(route?.distance).toBe(6);
    expect(route?.nodes).toEqual(['A', 'C', 'D']);
  });

  it('reverses OSM oneway=-1 links and their geometry', () => {
    const original: Edge = { ...edge('A', 'B', 10, 'AB'), coords: [[0, 0], [1, 1]] };
    const directed = normalizeOsmRoadDirection(original, '-1');
    expect(directed.u).toBe('B');
    expect(directed.v).toBe('A');
    expect(directed.coords).toEqual([[1, 1], [0, 0]]);
    expect(directed.oneway).toBe(true);
    const graph = new Map<string, Edge[]>([['B', [directed]]]);
    expect(shortestPath(graph, 'B', 'A', new Set())).not.toBeNull();
    expect(shortestPath(graph, 'A', 'B', new Set())).toBeNull();
  });

  it('does not traverse a one-way link backwards', () => {
    const graph = new Map<string, Edge[]>([['A', [edge('A', 'B', 10, 'AB')]]]);
    expect(shortestPath(graph, 'B', 'A', new Set())).toBeNull();
  });

  it('computes all reachable facility distances after a closure', () => {
    const ab = edge('A', 'B', 2, 'AB');
    const ba = { ...ab, u: 'B', v: 'A' };
    const bd = edge('B', 'D', 2, 'BD');
    const db = { ...bd, u: 'D', v: 'B' };
    const ac = edge('A', 'C', 5, 'AC');
    const ca = { ...ac, u: 'C', v: 'A' };
    const cd = edge('C', 'D', 1, 'CD');
    const dc = { ...cd, u: 'D', v: 'C' };
    const graph = new Map<string, Edge[]>([
      ['A', [ab, ac]],
      ['B', [ba, bd]],
      ['C', [ca, cd]],
      ['D', [db, dc]],
    ]);
    const distances = shortestDistances(graph, 'A', new Set(['AB']));
    expect(distances.get('D')).toBe(6);
    expect(distances.get('B')).toBe(8);
  });

  it('returns null when closures disconnect the destination', () => {
    const ab = edge('A', 'B', 2, 'AB');
    const graph = new Map<string, Edge[]>([['A', [ab]]]);
    expect(shortestPath(graph, 'A', 'B', new Set(['AB']))).toBeNull();
  });
});


describe('road-segment snapping', () => {
  it('projects points onto a road interior and splits the edge for routing', () => {
    const road: Edge = { ...edge('A', 'B', 1000, 'AB'), coords: [[0, 0], [0.01, 0]], oneway: false };
    const network = buildSnappedGraph([road], [
      { id: 'origin', point: [0.005, 0.0002] },
      { id: 'facility', point: [0.008, -0.0001] },
    ]);
    const origin = network.snapped.get('origin');
    const facility = network.snapped.get('facility');
    expect(origin?.node).not.toBe('A');
    expect(origin?.node).not.toBe('B');
    expect(origin?.distance).toBeLessThan(25);
    expect(facility?.distance).toBeLessThan(15);
    const route = shortestPath(network.adjacency, origin!.node, facility!.node, new Set());
    expect(route).not.toBeNull();
    expect(route!.distance).toBeGreaterThan(250);
    expect(route!.distance).toBeLessThan(400);
  });

  it('preserves one-way direction after splitting a road at a snapped point', () => {
    const road: Edge = { ...edge('A', 'B', 1000, 'AB'), coords: [[0, 0], [0.01, 0]], oneway: true };
    const network = buildSnappedGraph([road], [{ id: 'mid', point: [0.005, 0] }]);
    const mid = network.snapped.get('mid')!.node;
    expect(shortestPath(network.adjacency, 'A', mid, new Set())).not.toBeNull();
    expect(shortestPath(network.adjacency, mid, 'B', new Set())).not.toBeNull();
    expect(shortestPath(network.adjacency, 'B', mid, new Set())).toBeNull();
    expect(shortestPath(network.adjacency, mid, 'A', new Set())).toBeNull();
  });

  it('keeps a split road closed when its original link is simulated closed', () => {
    const road: Edge = { ...edge('A', 'B', 1000, 'AB'), coords: [[0, 0], [0.01, 0]], oneway: false };
    const network = buildSnappedGraph([road], [{ id: 'mid', point: [0.005, 0] }]);
    const mid = network.snapped.get('mid')!.node;
    expect(shortestPath(network.adjacency, 'A', mid, new Set(['AB']))).toBeNull();
  });

  it('coalesces coincident snaps and does not create endpoint self-loops', () => {
    const road: Edge = { ...edge('A', 'B', 1000, 'AB'), coords: [[0, 0], [0.01, 0]], oneway: false };
    const network = buildSnappedGraph([road], [
      { id: 'same-1', point: [0.005, 0] },
      { id: 'same-2', point: [0.005, 0] },
      { id: 'at-end', point: [0.01, 0] },
    ]);
    expect(network.snapped.get('same-1')?.node).toBe(network.snapped.get('same-2')?.node);
    expect(network.snapped.get('at-end')?.node).toBe('B');
    expect((network.adjacency.get('B') ?? []).every((candidate) => candidate.v !== 'B')).toBe(true);
    expect([...network.adjacency.values()].flat().every((candidate) => candidate.length > 0)).toBe(true);
  });
});


describe('healthcare facility data loading', () => {
  it('converts polygon and multipolygon healthcare facilities to interior snap points', () => {
    const facilities = parseFacilityFeatures([
      {
        type: 'Feature',
        properties: { id: 42, osm_type: 'way', name: 'Polygon Clinic', amenity: 'clinic' },
        geometry: { type: 'Polygon', coordinates: [[[0, 0], [0, 4], [4, 4], [4, 0], [0, 0]]] },
      },
      {
        type: 'Feature',
        properties: { id: 43, osm_type: 'relation', name: 'Large Hospital', healthcare: 'hospital' },
        geometry: { type: 'MultiPolygon', coordinates: [
          [[ [10, 10], [10, 11], [11, 11], [11, 10], [10, 10] ]],
          [[ [20, 20], [20, 24], [24, 24], [24, 20], [20, 20] ]],
        ] },
      },
    ]);
    expect(facilities).toHaveLength(2);
    expect(facilities[0].id).toBe('way:42');
    expect(facilities[0].point).toEqual([2, 2]);
    expect(facilities[1].id).toBe('relation:43');
    expect(facilities[1].point).toEqual([22, 22]);
  });

  it('places polygon healthcare access points outside interior holes', () => {
    const facilities = parseFacilityFeatures([{
      type: 'Feature',
      properties: { id: 'courtyard-clinic', name: 'Courtyard Clinic' },
      geometry: { type: 'Polygon', coordinates: [
        [[0, 0], [0, 10], [10, 10], [10, 0], [0, 0]],
        [[3, 3], [7, 3], [7, 7], [3, 7], [3, 3]],
      ] },
    }]);
    expect(facilities).toHaveLength(1);
    const [x, y] = facilities[0].point;
    expect(x).toBeGreaterThanOrEqual(0);
    expect(x).toBeLessThanOrEqual(10);
    expect(y).toBeLessThan(3);
  });

  it('retains valid facility points before their graph snap is assigned', () => {
    const facilities = parseFacilityFeatures([
      { type: 'Feature', properties: { id: 'clinic-1', name: 'North Clinic', amenity: 'clinic' }, geometry: { type: 'Point', coordinates: [90.25, 23.84] } },
      { type: 'Feature', properties: { id: 'hospital-2', name: 'Central Hospital', healthcare: 'hospital' }, geometry: { type: 'Point', coordinates: [90.26, 23.85] } },
      { type: 'Feature', properties: { id: 'bad-geometry' }, geometry: { type: 'Point', coordinates: [] } },
    ]);
    expect(facilities).toHaveLength(2);
    expect(facilities.map((facility) => facility.id)).toEqual(['clinic-1', 'hospital-2']);
    expect(facilities[0].node).toBe('');
    expect(facilities[0].point).toEqual([90.25, 23.84]);
  });
});


describe('population-weighted scenario recalculation', () => {
  it('recalculates nearest-facility distances when a directed road is closed', () => {
    const ab = edge('A', 'B', 2, 'AB');
    const ba = { ...ab, u: 'B', v: 'A' };
    const ac = edge('A', 'C', 5, 'AC');
    const ca = { ...ac, u: 'C', v: 'A' };
    const cb = edge('C', 'B', 5, 'CB');
    const bc = { ...cb, u: 'B', v: 'C' };
    const graph = new Map<string, Edge[]>([['A', [ab, ac]], ['B', [ba, bc]], ['C', [ca, cb]]]);
    const facility = { id: 'clinic', name: 'Clinic', category: 'clinic', point: [0, 0] as [number, number], node: 'B', snapMetres: 3 };
    const baseline = nearestFacilityDistances(graph, [facility], new Set());
    const disrupted = nearestFacilityDistances(graph, [facility], new Set(['AB']));
    expect(baseline.get('A')).toBe(5);
    expect(disrupted.get('A')).toBe(13);
    const result = calculatePopulationScenario([
      { node_id: 'A', population: 100, snap_distance_m: 10 },
      { node_id: 'B', population: 50, snap_distance_m: 5 },
    ], baseline, disrupted);
    expect(result.baselineReachable).toBe(150);
    expect(result.closureReachable).toBe(150);
    expect(result.longerRoute).toBe(100);
    expect(result.newlyUnreachable).toBe(0);
    expect(result.meanDetour).toBeCloseTo(5.333333, 5);
  });
});



describe('flood-condition screening presets', () => {
  const candidates = [
    { key: 'stable-a', exposure: 100, stable: true },
    { key: 'stable-b', exposure: 80, stable: true },
    { key: 'stable-c', exposure: 60, stable: true },
    { key: 'stable-d', exposure: 40, stable: true },
    { key: 'sensitive-a', exposure: 120, stable: false },
    { key: 'sensitive-b', exposure: 90, stable: false },
    { key: 'sensitive-c', exposure: 30, stable: false },
    { key: 'sensitive-d', exposure: 10, stable: false },
  ];

  it('keeps the baseline network intact', () => {
    expect(selectFloodConditionCandidateKeys(candidates, 'baseline')).toEqual([]);
  });

  it('selects the highest-overlap stable corridor links for localized stress', () => {
    expect(selectFloodConditionCandidateKeys(candidates, 'localized')).toEqual(['stable-a']);
  });

  it('adds only the highest-overlap sensitive links to the stable set for moderate stress', () => {
    expect(selectFloodConditionCandidateKeys(candidates, 'moderate')).toEqual(['stable-a', 'stable-b', 'stable-c', 'stable-d', 'sensitive-a']);
  });

  it('uses every available matched exposure candidate for widespread stress', () => {
    expect(selectFloodConditionCandidateKeys(candidates, 'high')).toHaveLength(candidates.length);
  });

  it('does not invent closures when there are no matched exposure candidates', () => {
    expect(selectFloodConditionCandidateKeys([], 'localized')).toEqual([]);
    expect(selectFloodConditionCandidateKeys([], 'moderate')).toEqual([]);
    expect(selectFloodConditionCandidateKeys([], 'high')).toEqual([]);
  });
});


describe('screened road-link search', () => {
  const links = [
    { key: 'way:101', label: 'North access road', highway: 'residential', wayId: '101', endpointKey: 'A|B' },
    { key: 'way:202', label: 'Market Street', highway: 'tertiary', wayId: '202', endpointKey: 'C|D' },
    { key: 'way:303', label: 'Unnamed link', highway: 'service', wayId: '303', endpointKey: 'NODE-7|NODE-8' },
  ];

  it('matches road names and classes without case sensitivity', () => {
    expect(filterCandidateLinks(links, 'MARKET').map((item) => item.wayId)).toEqual(['202']);
    expect(filterCandidateLinks(links, 'RESIDENTIAL').map((item) => item.wayId)).toEqual(['101']);
  });

  it('matches exact OSM way IDs and endpoint node pairs', () => {
    expect(filterCandidateLinks(links, '303').map((item) => item.key)).toEqual(['way:303']);
    expect(filterCandidateLinks(links, 'node-7|node-8').map((item) => item.key)).toEqual(['way:303']);
  });

  it('returns the full ranked candidate list for an empty query and no rows for an unmatched query', () => {
    expect(filterCandidateLinks(links, '  ')).toEqual(links);
    expect(filterCandidateLinks(links, 'nonexistent')).toEqual([]);
  });
});


describe('facility impact matrix filters', () => {
  const rows = [
    { facility: { id: 'node:1', name: 'Central Hospital', category: 'hospital' }, beforeDistance: 100, afterDistance: 250, delta: 150 },
    { facility: { id: 'way:2', name: 'Community Clinic', category: 'clinic' }, beforeDistance: 300, afterDistance: undefined, delta: null },
    { facility: { id: 'node:3', name: 'Health Post', category: 'health_post' }, beforeDistance: 500, afterDistance: 500, delta: 0 },
    { facility: { id: 'node:4', name: 'Unrouted Facility', category: 'clinic' }, beforeDistance: undefined, afterDistance: undefined, delta: null },
  ];

  it('searches facility name, category and source ID without case sensitivity', () => {
    expect(filterFacilityImpactRows(rows, 'HOSPITAL', 'all').map((row) => row.facility.id)).toEqual(['node:1']);
    expect(filterFacilityImpactRows(rows, 'WAY:2', 'all').map((row) => row.facility.id)).toEqual(['way:2']);
    expect(filterFacilityImpactRows(rows, 'clinic', 'all').map((row) => row.facility.id)).toEqual(['way:2', 'node:4']);
  });

  it('separates all, impacted and newly disconnected facilities', () => {
    expect(filterFacilityImpactRows(rows, '', 'all')).toHaveLength(4);
    expect(filterFacilityImpactRows(rows, '', 'impacted').map((row) => row.facility.id)).toEqual(['node:1', 'way:2']);
    expect(filterFacilityImpactRows(rows, '', 'disconnected').map((row) => row.facility.id)).toEqual(['way:2']);
  });

  it('combines text search and impact state filters', () => {
    expect(filterFacilityImpactRows(rows, 'clinic', 'disconnected').map((row) => row.facility.id)).toEqual(['way:2']);
  });
});


describe('OSM maxspeed units and directionality', () => {
  it('converts mph and knots to km/h and preserves km/h values', () => {
    expect(parseMaxspeedKmh('30 mph')).toBeCloseTo(48.28032, 5);
    expect(parseMaxspeedKmh('50 km/h')).toBe(50);
    expect(parseMaxspeedKmh('20 knots')).toBeCloseTo(37.04, 5);
  });

  it('uses the lowest unconditional limit and ignores conditional or symbolic values', () => {
    expect(parseMaxspeedKmh('30 mph; 50 km/h')).toBeCloseTo(48.28032, 5);
    expect(parseMaxspeedKmh(['60', '40'])).toBe(40);
    expect(parseMaxspeedKmh('30 mph @ (wet)')).toBeNull();
    expect(parseMaxspeedKmh('GB:urban')).toBeNull();
    expect(parseMaxspeedKmh('signals')).toBeNull();
  });

  it('treats implicit roundabouts as one-way unless explicitly tagged otherwise', () => {
    const base = edge('A', 'B', 100, 'roundabout');
    expect(normalizeOsmRoadDirection(base, undefined, 'roundabout').oneway).toBe(true);
    expect(normalizeOsmRoadDirection(base, 'no', 'roundabout').oneway).toBe(false);
  });

  it('marks reversible and unrecognized direction tags as non-routable', () => {
    const base = edge('A', 'B', 100, 'dynamic');
    expect(normalizeOsmRoadDirection(base, 'reversible').directionalityUnknown).toBe(true);
    expect(normalizeOsmRoadDirection(base, 'alternating').directionalityUnknown).toBe(true);
    expect(normalizeOsmRoadDirection(base, 'unexpected-value').directionalityUnknown).toBe(true);
    expect(normalizeOsmRoadDirection(base, 'yes').directionalityUnknown).toBe(false);
  });

  it('excludes unresolved-direction roads from snapping and graph construction', () => {
    const dynamic = {
      ...normalizeOsmRoadDirection(
        { ...edge('A', 'B', 100, 'dynamic'), coords: [[0, 0], [0.01, 0]] },
        'reversible',
      ),
    };
    const graph = buildSnappedGraph([dynamic], [{ id: 'origin', point: [0.005, 0] }]);
    expect(graph.adjacency.size).toBe(0);
    expect(graph.snapped.size).toBe(0);
  });
});

describe('road geometry length validation', () => {
  it('uses the full polyline length when the declared length is missing or invalid', () => {
    const roads = parseRoadFeatures([
      {
        type: 'Feature',
        properties: { id: 900, u: 'A', v: 'B', highway: 'residential', length: -10 },
        geometry: {
          type: 'LineString',
          coordinates: [[0, 0], [0.01, 0], [0.01, 0.01]],
        },
      },
    ]);
    expect(roads).toHaveLength(1);
    expect(roads[0].length).toBeGreaterThan(2000);
  });

  it('drops zero-length geometry even if its declared length is positive', () => {
    const roads = parseRoadFeatures([
      {
        type: 'Feature',
        properties: { id: 901, u: 'A', v: 'B', highway: 'residential', length: 100 },
        geometry: { type: 'LineString', coordinates: [[0, 0], [0, 0]] },
      },
    ]);
    expect(roads).toHaveLength(0);
  });

  it('converts an mph maxspeed to km/h when parsing a road feature', () => {
    const roads = parseRoadFeatures([
      {
        type: 'Feature',
        properties: { id: 902, u: 'A', v: 'B', highway: 'residential', maxspeed: '30 mph', length: 100 },
        geometry: { type: 'LineString', coordinates: [[0, 0], [0.01, 0]] },
      },
    ]);
    expect(roads[0].speed).toBeCloseTo(48.28032, 5);
  });
});


it('does not add invalid or zero-length edges to the snapped graph', () => {
  const invalid = { ...edge('A', 'B', 0, 'zero'), coords: [[0, 0], [0, 0]] as [number, number][] };
  const network = buildSnappedGraph([invalid], []);
  expect(network.adjacency.size).toBe(0);
  expect(network.snapped.size).toBe(0);
});
