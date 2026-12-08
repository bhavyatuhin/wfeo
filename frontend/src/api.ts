export interface Health {
  status: string;
  service: string;
  version: string;
  time_utc: string;
}

async function apiRequest<T>(path: string, baseUrl = "", init?: RequestInit): Promise<T> {
  const response = await fetch(`${baseUrl.replace(/\/$/, "")}${path}`, init);
  if (!response.ok) {
    let detail = "";
    try {
      const body = (await response.json()) as { detail?: string };
      detail = body.detail ? `: ${body.detail}` : "";
    } catch {
      // The server may return a non-JSON proxy or deployment error.
    }
    throw new Error(`API request failed (${response.status})${detail}`);
  }
  return (await response.json()) as T;
}

export function fetchHealth(signal?: AbortSignal): Promise<Health> {
  return apiRequest<Health>("/api/health", "", { signal });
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

export interface NetworkScenarioRoute {
  facility_id: string;
  facility_name: string;
  facility_category: string;
  facility_snap_distance_m: number;
  facility_snap_method: string;
  origin_to_facility_baseline_status: string;
  origin_to_facility_baseline_distance_m: number | null;
  origin_to_facility_closure_status: string;
  origin_to_facility_closure_distance_m: number | null;
  origin_to_facility_detour_m: number | null;
  origin_to_facility_detour_percent: number | null;
  origin_to_facility_effect: string;
  facility_to_origin_baseline_status: string;
  facility_to_origin_baseline_distance_m: number | null;
  facility_to_origin_closure_status: string;
  facility_to_origin_closure_distance_m: number | null;
  facility_to_origin_detour_m: number | null;
  facility_to_origin_detour_percent: number | null;
  facility_to_origin_effect: string;
}

export interface NetworkScenarioRouteFeature {
  type: "Feature";
  geometry: {
    type: "LineString";
    coordinates: number[][];
  };
  properties: {
    route_type: "baseline" | "alternative" | "closed-link";
    facility_id?: string;
    facility_name?: string;
    distance_m?: number | null;
    detour_m?: number | null;
    way_id?: string | null;
    segment_key?: string;
  };
}

export interface NetworkScenarioResult {
  scenario_id: string;
  scenario_name: string;
  study_id: "savar" | "bhayli";
  generated_utc: string;
  scenario_assumption: string;
  origin: {
    node_id: string;
    snap_distance_m: number;
    location_basis: string;
  };
  closure: {
    way_id: string;
    directed_edges_removed: number;
    physical_segments_removed: number;
    total_removed_edge_length_m: number;
    oneway_tags: string[];
  };
  graph: {
    nodes: number;
    directed_edges: number;
    directed_edges_after_closure: number;
    skipped_road_features: number;
    nodes_spread_over_1m: number;
    maximum_node_coordinate_spread_m: number;
  };
  facility_count: number;
  directions: {
    origin_to_facility: NetworkDirectionSummary;
    facility_to_origin: NetworkDirectionSummary;
  };
  routes: NetworkScenarioRoute[];
  route_geometries: {
    type: "FeatureCollection";
    features: NetworkScenarioRouteFeature[];
  };
  limitations: string[];
  input_paths: Record<string, string | null>;
}

export function fetchNetworkScenarios(
  baseUrl = "",
  signal?: AbortSignal,
): Promise<NetworkScenarioList> {
  return apiRequest<NetworkScenarioList>("/api/network/scenarios", baseUrl, { signal });
}

export function runNetworkScenario(
  scenarioId: string,
  baseUrl = "",
  signal?: AbortSignal,
): Promise<NetworkScenarioResult> {
  return apiRequest<NetworkScenarioResult>(
    `/api/network/scenarios/${encodeURIComponent(scenarioId)}/run`,
    baseUrl,
    { method: "POST", signal },
  );
}
