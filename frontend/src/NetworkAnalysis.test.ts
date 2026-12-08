import { describe, expect, it } from 'vitest';
import { shortestDistances, shortestPath, type Edge } from './NetworkAnalysis';

function edge(u: string, v: string, length: number, key: string): Edge {
  return { u, v, length, key, coords: [], highway: 'residential', name: key, speed: 20, oneway: false };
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
    expect(distances.has('B')).toBe(false);
  });

  it('returns null when closures disconnect the destination', () => {
    const ab = edge('A', 'B', 2, 'AB');
    const graph = new Map<string, Edge[]>([['A', [ab]]]);
    expect(shortestPath(graph, 'A', 'B', new Set(['AB']))).toBeNull();
  });
});
