import { describe, expect, it } from 'vitest';
import { buildFacilityImpactCsv, buildScenarioJson, type ScenarioExport } from './ScenarioExport';

const report: ScenarioExport = {
  schemaVersion: 2, generatedAt: '2026-12-09T12:00:00.000Z',
  studyArea: { id: 'savar', name: 'Savar' },
  origin: { longitude: 90.2, latitude: 23.8, roadSnapOffsetM: 12 },
  scenario: { type: 'hypothetical-road-closure', conditionPreset: 'manual', conditionLabel: 'Manual link selection', selectionRule: 'Operator-selected links.', candidateCounts: { stable: 1, sensitivity: 0, selected: 1 }, closureLinkKeys: ['way/123'], selectedClosureCount: 1, disconnectedFacilityCount: 1, detouredFacilityCount: 2, facilityCount: 3, interpretation: 'Hypothetical network stress test.' },
  selectedLinkScreening: [],
  facilityImpacts: [{ id: 'h1', name: 'Clinic, North', category: 'clinic', baselineDistanceM: 1000, disruptedDistanceM: null, deltaM: null, snapOffsetM: 18, impact: 'DISCONNECTED' }],
};

describe('scenario exports', () => {
  it('serializes a complete, versioned scenario report as JSON', () => {
    const parsed = JSON.parse(buildScenarioJson(report));
    expect(parsed.schemaVersion).toBe(2);
    expect(parsed.scenario.conditionPreset).toBe('manual');
    expect(parsed.scenario.closureLinkKeys).toEqual(['way/123']);
    expect(parsed.facilityImpacts[0].disruptedDistanceM).toBeNull();
    expect(parsed.studyArea.id).toBe('savar');
  });
  it('exports facility impacts as quoted CSV with a header and null-safe values', () => {
    const csv = buildFacilityImpactCsv(report.facilityImpacts);
    expect(csv).toContain('"facility_id","facility_name"');
    expect(csv).toContain('"h1","Clinic, North","clinic","1000","","","18","DISCONNECTED"');
  });
  it('neutralizes spreadsheet formula prefixes in CSV fields', () => {
    const csv = buildFacilityImpactCsv([{ ...report.facilityImpacts[0], name: '=HYPERLINK("https://example.com")' }]);
    expect(csv).toContain("\"'=HYPERLINK(\"\"https://example.com\"\")\"");
  });
});