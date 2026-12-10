export type FacilityImpactExportRow = {
  id: string;
  name: string;
  category: string;
  baselineDistanceM: number | null;
  disruptedDistanceM: number | null;
  deltaM: number | null;
  snapOffsetM: number;
  baselineTravelTimeMinutes: number | null;
  depthAdjustedTravelTimeMinutes: number | null;
  travelTimeDeltaMinutes: number | null;
  impact: 'NO BASELINE' | 'DISCONNECTED' | 'DETOUR' | 'NO CHANGE';
};

export type ScenarioExport = {
  schemaVersion: 4;
  generatedAt: string;
  studyArea: { id: string; name: string };
  origin: { longitude: number; latitude: number; roadSnapOffsetM: number };
  depthScenario: {
    modelId: string;
    citation: string;
    doi: string;
    equation: string;
    assumedStandingWaterDepthMm: number;
    selectedExposedLinkCount: number;
    slowedLinkCount: number;
    impassableLinkCount: number;
    depthSource: 'scenario_assumption';
    localCalibrationStatus: 'not-calibrated';
    flowVelocityStatus: 'not-modelled';
    interpretation: string;
  };
  interventionRankingRule: string;
  scenario: {
    type: 'hypothetical-road-closure' | 'flood-stress-screening';
    conditionPreset: 'baseline' | 'localized' | 'moderate' | 'high' | 'manual';
    conditionLabel: string;
    selectionRule: string;
    candidateCounts: { stable: number; sensitivity: number; selected: number };
    closureLinkKeys: string[];
    selectedClosureCount: number;
    disconnectedFacilityCount: number;
    detouredFacilityCount: number;
    facilityCount: number;
    interpretation: string;
  };
  populationReference?: {
    year: number;
    source: string;
    estimatedStudyPopulation: number;
    newlyUnreachablePopulation: number;
    referenceClosureWayId: string;
    activeScenario?: {
      total: number;
      baselineReachable: number;
      closureReachable: number;
      newlyUnreachable: number;
      longerRoute: number;
      meanBaseline: number | null;
      meanClosure: number | null;
      meanDetour: number | null;
      cellCount: number;
    };
    note: string;
  };
  selectedLinkScreening: Array<{
    key: string;
    label: string;
    disconnectedFacilities: number;
    aggregateAdditionalDistanceM: number;
    exposureOverlapM: number;
    flowEvidence: 'stable' | 'sensitivity';
  }>;
  facilityImpacts: FacilityImpactExportRow[];
};

function csvCell(value: unknown): string {
  let text = value === null || value === undefined ? '' : String(value);
  if (/^[=+@\-\t\r]/.test(text)) text = "'" + text;
  return '"' + text.replace(/"/g, '""') + '"';
}

export function buildFacilityImpactCsv(rows: FacilityImpactExportRow[]): string {
  const header = ['facility_id', 'facility_name', 'category', 'baseline_network_distance_m', 'disrupted_network_distance_m', 'distance_change_m', 'road_snap_offset_m', 'baseline_travel_time_min', 'depth_adjusted_travel_time_min', 'travel_time_change_min', 'impact'];
  return [header, ...rows.map((row) => [
    row.id, row.name, row.category, row.baselineDistanceM, row.disruptedDistanceM,
    row.deltaM, row.snapOffsetM, row.baselineTravelTimeMinutes, row.depthAdjustedTravelTimeMinutes, row.travelTimeDeltaMinutes, row.impact,
  ])].map((line) => line.map(csvCell).join(',')).join('\r\n') + '\r\n';
}

export function buildScenarioJson(report: ScenarioExport): string {
  return JSON.stringify(report, null, 2) + '\n';
}
