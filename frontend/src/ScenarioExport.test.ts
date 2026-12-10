import { describe, expect, it } from 'vitest';
import { buildFacilityImpactCsv, buildScenarioJson, type ScenarioExport } from './ScenarioExport';

const report: ScenarioExport = {
  schemaVersion: 3, generatedAt: '2026-12-09T12:00:00.000Z',
  studyArea: { id: 'savar', name: 'Savar' },
  origin: { longitude: 90.2, latitude: 23.8, roadSnapOffsetM: 12 },
  depthScenario: { modelId: 'pregnolato-2017', citation: 'Pregnolato et al. (2017)', doi: '10.1016/j.trd.2017.06.020', equation: 'v(w)', assumedStandingWaterDepthMm: 100, selectedExposedLinkCount: 1, slowedLinkCount: 1, impassableLinkCount: 0, depthSource: 'scenario_assumption', localCalibrationStatus: 'not-calibrated', flowVelocityStatus: 'not-modelled', interpretation: 'Hypothetical depth scenario.' },
  scenario: { type: 'hypothetical-road-closure', conditionPreset: 'manual', conditionLabel: 'Manual link selection', selectionRule: 'Operator-selected links.', candidateCounts: { stable: 1, sensitivity: 0, selected: 1 }, closureLinkKeys: ['way/123'], selectedClosureCount: 1, disconnectedFacilityCount: 1, detouredFacilityCount: 2, facilityCount: 3, interpretation: 'Hypothetical network stress test.' },
  interventionRankingRule: 'Disconnected facilities, then aggregate detour, then exposure overlap.',
  selectedLinkScreening: [],
  facilityImpacts: [{ id: 'h1', name: 'Clinic, North', category: 'clinic', baselineDistanceM: 1000, disruptedDistanceM: null, deltaM: null, snapOffsetM: 18, baselineTravelTimeMinutes: 3, depthAdjustedTravelTimeMinutes: 4, travelTimeDeltaMinutes: 1, impact: 'DISCONNECTED' }],
};

describe('scenario exports', () => {
  it('serializes a complete, versioned scenario report as JSON', () => {
    const parsed = JSON.parse(buildScenarioJson(report));
    expect(parsed.schemaVersion).toBe(3);
    expect(parsed.depthScenario.localCalibrationStatus).toBe('not-calibrated');
    expect(parsed.depthScenario.assumedStandingWaterDepthMm).toBe(100);
    expect(parsed.scenario.conditionPreset).toBe('manual');
    expect(parsed.interventionRankingRule).toContain('aggregate detour');
    expect(parsed.scenario.closureLinkKeys).toEqual(['way/123']);
    expect(parsed.facilityImpacts[0].disruptedDistanceM).toBeNull();
    expect(parsed.studyArea.id).toBe('savar');
  });
  it('exports facility impacts as quoted CSV with a header and null-safe values', () => {
    const csv = buildFacilityImpactCsv(report.facilityImpacts);
    expect(csv).toContain('"facility_id","facility_name"');
    expect(csv).toContain('"h1","Clinic, North","clinic","1000","","","18","3","4","1","DISCONNECTED"');
  });
  it('neutralizes spreadsheet formula prefixes in CSV fields', () => {
    const csv = buildFacilityImpactCsv([{ ...report.facilityImpacts[0], name: '=HYPERLINK("https://example.com")' }]);
    expect(csv).toContain("\"'=HYPERLINK(\"\"https://example.com\"\")\"");
  });
});