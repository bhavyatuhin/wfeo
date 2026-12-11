import { describe, expect, it } from 'vitest';
import {
  DEPTH_SPEED_MODEL,
  edgeTravelTimeMinutes,
  shortestTimePath,
  shortestTravelTimes,
  speedAtStandingWaterDepth,
  type TravelEdge,
} from './FloodTransportModel';

function edge(u: string, v: string, length: number, speed: number, key: string): TravelEdge {
  return { u, v, length, speed, key };
}

describe('literature-based standing-water speed function', () => {
  it('caps the literature curve at the road free-flow speed', () => {
    expect(speedAtStandingWaterDepth(0, 30).modelSpeedKmh).toBe(30);
    expect(speedAtStandingWaterDepth(0, 30).passability).toBe('unaffected');
  });

  it('reduces speed monotonically over the modelled depth range', () => {
    const speeds = [0, 25, 50, 100, 150, 200, 250, 299]
      .map((depth) => speedAtStandingWaterDepth(depth, 50).modelSpeedKmh);
    for (let i = 1; i < speeds.length; i++) expect(speeds[i]).toBeLessThanOrEqual(speeds[i - 1]);
    expect(speedAtStandingWaterDepth(100, 50).passability).toBe('slowed');
  });

  it('uses the published 0.30 m screening limit as impassable', () => {
    const impact = speedAtStandingWaterDepth(300, 50);
    expect(impact.modelSpeedKmh).toBe(0);
    expect(impact.passability).toBe('impassable');
    expect(impact.modelId).toBe(DEPTH_SPEED_MODEL.id);
  });

  it('rejects invalid depth and free-flow speed inputs', () => {
    expect(() => speedAtStandingWaterDepth(-1, 30)).toThrow(RangeError);
    expect(() => speedAtStandingWaterDepth(Number.NaN, 30)).toThrow(RangeError);
    expect(() => speedAtStandingWaterDepth(10, 0)).toThrow(RangeError);
  });

  it('leaves unassigned edges at their baseline speed', () => {
    const road = edge('A', 'B', 1000, 20, 'AB');
    expect(edgeTravelTimeMinutes(road, new Map())).toBeCloseTo(3);
  });
});

describe('depth-adjusted time-dependent routing', () => {
  const shortFast = edge('A', 'B', 1000, 50, 'short-fast');
  const shortFastEnd = edge('B', 'D', 1000, 50, 'short-fast-end');
  const longDry = edge('A', 'C', 1800, 30, 'long-dry');
  const longDryEnd = edge('C', 'D', 1800, 30, 'long-dry-end');
  const graph = new Map<string, TravelEdge[]>([
    ['A', [shortFast, longDry]],
    ['B', [shortFastEnd]],
    ['C', [longDryEnd]],
  ]);

  it('uses time, not distance, to select a route under standing-water conditions', () => {
    const baseline = shortestTimePath(graph, 'A', 'D', new Map());
    const flooded = shortestTimePath(graph, 'A', 'D', new Map([
      ['short-fast', 200],
      ['short-fast-end', 200],
    ]));
    expect(baseline?.nodes).toEqual(['A', 'B', 'D']);
    expect(flooded?.nodes).toEqual(['A', 'C', 'D']);
    expect(flooded!.minutes).toBeGreaterThan(baseline!.minutes);
  });

  it('treats 300 mm water as a removed edge and recalculates an alternate route', () => {
    const times = shortestTravelTimes(graph, 'A', new Map([['short-fast', 300]]));
    expect(times.get('D')).toBeCloseTo(7.2);
  });

  it('does not silently cross an impassable depth edge when no alternative exists', () => {
    const isolated = new Map<string, TravelEdge[]>([['A', [shortFast]]]);
    expect(shortestTimePath(isolated, 'A', 'B', new Map([['short-fast', 300]]))).toBeNull();
  });

  it('does not apply unobserved flow velocity as an invented speed penalty', () => {
    expect(speedAtStandingWaterDepth(80, 30).flowVelocityStatus).toBe('not-modelled');
  });
});


describe("edgeTravelTimeMinutes input validation", () => {
  it.each([
    { length: 0, speed: 30 },
    { length: -1, speed: 30 },
    { length: Number.NaN, speed: 30 },
    { length: 100, speed: 0 },
    { length: 100, speed: -5 },
    { length: 100, speed: Number.POSITIVE_INFINITY },
  ])("rejects invalid edge length/speed: $length m at $speed km/h", ({ length, speed }) => {
    expect(() =>
      edgeTravelTimeMinutes({ key: "bad", u: "a", v: "b", length, speed }, new Map()),
    ).toThrow(RangeError);
  });
});
