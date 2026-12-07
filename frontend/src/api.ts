export interface Health {
  status: string;
  service: string;
  version: string;
  time_utc: string;
}

export async function fetchHealth(signal?: AbortSignal): Promise<Health> {
  const response = await fetch("/api/health", { signal });
  if (!response.ok) {
    throw new Error(`Backend responded with HTTP ${response.status}`);
  }
  return (await response.json()) as Health;
}


export interface NetworkScenarioAvailability {
  scenario_id: string;
  name: string;
  study_id: "savar" | "bhayli";
  description: string;
  available: boolean;
  missing_inputs: string[];
  closure: Record<string, string | number>;
  limitations: string[];
}

export interface NetworkScenarioList {
  scenarios: NetworkScenarioAvailability[];
}

export interface NetworkDirectionSummary {
  baseline_reachable: number;
  closure_reachable: number;
  newly_unreachable: number;
  facilities_with_longer_routes: number;
  median_detour_m_all_routes: number | null;
  median_detour_m_affected_routes: number | null;
  maximum_detour_m: number | null;
}

export interface NetworkScenarioResult {
  scenario_id: string;
  scenario_name: string;
  study_id: "savar" | "bhayli";
  generated_utc: string;
  scenario_assumption: string;
  facility_count: number;
  directions: {
    origin_to_facility: NetworkDirectionSummary;
    facility_to_origin: NetworkDirectionSummary;
  };
  limitations: string[];
}

export async function fetchNetworkScenarios(signal?: AbortSignal): Promise<NetworkScenarioList> {
  const response = await fetch("/api/network/scenarios", { signal });
  if (!response.ok) {
    throw new Error(`Network scenario service responded with HTTP ${response.status}`);
  }
  return (await response.json()) as NetworkScenarioList;
}

export async function runNetworkScenario(
  scenarioId: string,
  signal?: AbortSignal,
): Promise<NetworkScenarioResult> {
  const response = await fetch(
    `/api/network/scenarios/${encodeURIComponent(scenarioId)}/run`,
    { method: "POST", signal },
  );
  if (!response.ok) {
    throw new Error(`Network scenario recomputation failed with HTTP ${response.status}`);
  }
  return (await response.json()) as NetworkScenarioResult;
}
