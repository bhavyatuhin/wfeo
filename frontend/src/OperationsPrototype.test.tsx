import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import OperationsPrototype from "./OperationsPrototype";

const scenarios = {
  scenarios: [{
    scenario_id: "bhayli_ford",
    name: "Bhayli mapped-ford closure stress test",
    study_id: "bhayli",
    description: "Hypothetical removal of the mapped ford way.",
    available: true,
    missing_inputs: [],
    closure: { way_id: "929704234" },
    limitations: ["Hypothetical only."],
  }, {
    scenario_id: "savar_n5_2023",
    name: "Savar N5 reported-event segment stress test",
    study_id: "savar",
    description: "Hypothetical removal of one nearby N5 segment.",
    available: true,
    missing_inputs: [],
    closure: { way_id: "384957857" },
    limitations: ["Landmark is not event GPS."],
  }],
};

const result = {
  scenario_id: "bhayli_ford",
  scenario_name: "Bhayli mapped-ford closure stress test",
  study_id: "bhayli",
  generated_utc: "2026-12-08T10:00:00Z",
  scenario_assumption: "Hypothetical mapped-ford closure only.",
  origin: { node_id: "1", snap_distance_m: 12, location_basis: "Mapped point" },
  closure: { way_id: "929704234", directed_edges_removed: 2, physical_segments_removed: 1, total_removed_edge_length_m: 105, oneway_tags: ["no"] },
  graph: { nodes: 120, directed_edges: 240, directed_edges_after_closure: 238, skipped_road_features: 0, nodes_spread_over_1m: 0, maximum_node_coordinate_spread_m: 0 },
  facility_count: 2,
  directions: {
    origin_to_facility: { baseline_reachable: 2, closure_reachable: 2, newly_unreachable: 0, facilities_with_longer_routes: 2, median_detour_m_all_routes: 120, median_detour_m_affected_routes: 120, maximum_detour_m: 180 },
    facility_to_origin: { baseline_reachable: 2, closure_reachable: 2, newly_unreachable: 0, facilities_with_longer_routes: 1, median_detour_m_all_routes: 50, median_detour_m_affected_routes: 50, maximum_detour_m: 50 },
  },
  routes: [{
    facility_id: "f1", facility_name: "Central Clinic", facility_category: "clinic", facility_snap_distance_m: 5, facility_snap_method: "mapped_point",
    origin_to_facility_baseline_status: "reachable", origin_to_facility_baseline_distance_m: 500, origin_to_facility_closure_status: "reachable", origin_to_facility_closure_distance_m: 680, origin_to_facility_detour_m: 180, origin_to_facility_detour_percent: 36, origin_to_facility_effect: "longer",
    facility_to_origin_baseline_status: "reachable", facility_to_origin_baseline_distance_m: 500, facility_to_origin_closure_status: "reachable", facility_to_origin_closure_distance_m: 500, facility_to_origin_detour_m: 0, facility_to_origin_detour_percent: 0, facility_to_origin_effect: "unchanged_or_shorter",
  }, {
    facility_id: "f2", facility_name: "Community Health Centre", facility_category: "clinic", facility_snap_distance_m: 8, facility_snap_method: "mapped_point",
    origin_to_facility_baseline_status: "reachable", origin_to_facility_baseline_distance_m: 600, origin_to_facility_closure_status: "reachable", origin_to_facility_closure_distance_m: 720, origin_to_facility_detour_m: 120, origin_to_facility_detour_percent: 20, origin_to_facility_effect: "longer",
    facility_to_origin_baseline_status: "reachable", facility_to_origin_baseline_distance_m: 600, facility_to_origin_closure_status: "reachable", facility_to_origin_closure_distance_m: 650, facility_to_origin_detour_m: 50, facility_to_origin_detour_percent: 8.3, facility_to_origin_effect: "longer",
  }],
  route_geometries: { type: "FeatureCollection", features: [{
    type: "Feature",
    geometry: { type: "LineString", coordinates: [[73.1, 22.2], [73.11, 22.21]] },
    properties: { route_type: "alternative", facility_id: "f1", facility_name: "Central Clinic", distance_m: 680, detour_m: 180 },
  }] },
  limitations: ["Hypothetical only.", "Distances are not travel times."],
  input_paths: { roads: "roads.geojson", facilities: "facilities.geojson", origin: null },
};

function mockApi(runResponse: unknown = result) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.endsWith("/api/network/scenarios")) {
      return new Response(JSON.stringify(scenarios), { status: 200, headers: { "Content-Type": "application/json" } });
    }
    if (url.endsWith("/api/network/scenarios/bhayli_ford/run") && init?.method === "POST") {
      return new Response(JSON.stringify(runResponse), { status: 200, headers: { "Content-Type": "application/json" } });
    }
    return new Response(JSON.stringify({ detail: "Not found" }), { status: 404, headers: { "Content-Type": "application/json" } });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

afterEach(() => vi.unstubAllGlobals());

describe("OperationsPrototype", () => {
  it("starts unknown and never treats missing readings as safe", async () => {
    mockApi();
    render(<OperationsPrototype studyName="Bhayli, Vadodara, India" isBhayli />);
    expect(screen.getByText("UNKNOWN")).toHaveTextContent("UNKNOWN");
    expect(screen.getByText("No sample recorded in this session.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Acknowledge advisory" })).toBeDisabled();
    expect(await screen.findByText("Bhayli mapped-ford closure stress test")).toBeInTheDocument();
  });

  it("requires warning samples and human verification before recomputing the backend scenario", async () => {
    const fetchMock = mockApi();
    render(<OperationsPrototype studyName="Bhayli, Vadodara, India" isBhayli />);
    const slider = screen.getByRole("slider", { name: "Synthetic water level reading" });
    fireEvent.change(slider, { target: { value: "50" } });
    const add = screen.getByRole("button", { name: "Add synthetic sample" });
    fireEvent.click(add);
    fireEvent.click(add);
    expect(screen.getByText("UNKNOWN")).toHaveTextContent("UNKNOWN");
    fireEvent.click(add);
    expect(screen.getByText("WARNING")).toHaveTextContent("WARNING");
    fireEvent.click(screen.getByRole("button", { name: "Acknowledge advisory" }));
    fireEvent.click(screen.getByRole("button", { name: "Record demo field check" }));
    fireEvent.click(await screen.findByRole("button", { name: "Run Bhayli mapped-ford scenario" }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledWith("/api/network/scenarios/bhayli_ford/run", expect.objectContaining({ method: "POST" })));
    expect((await screen.findAllByText("2 / 2")).length).toBeGreaterThan(0);
    expect(screen.getByText("+120.0 m")).toBeInTheDocument();
    expect(screen.getByText(/Central Clinic · \+180.0 m/)).toBeInTheDocument();
    expect(screen.getByText(/Distances are not travel times/)).toBeInTheDocument();
  });

  it("shows UNKNOWN during synthetic feed outage and restores without inventing samples", async () => {
    mockApi();
    render(<OperationsPrototype studyName="Savar, Bangladesh" isBhayli={false} />);
    fireEvent.change(screen.getByRole("slider", { name: "Synthetic water level reading" }), { target: { value: "60" } });
    const add = screen.getByRole("button", { name: "Add synthetic sample" });
    fireEvent.click(add);
    fireEvent.click(add);
    fireEvent.click(add);
    expect(screen.getByText("WARNING")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Simulate feed outage" }));
    expect(screen.getByText("UNKNOWN")).toHaveTextContent("UNKNOWN");
    fireEvent.click(screen.getByRole("button", { name: "Restore demo feed" }));
    expect(screen.getByText("UNKNOWN")).toHaveTextContent("UNKNOWN");
    expect(screen.getByRole("button", { name: "Run Savar N5 scenario" })).toBeDisabled();
    expect(screen.queryByText(/Bhayli mapped-ford/)).not.toBeInTheDocument();
  });

  it("rejects invalid threshold ordering", () => {
    mockApi();
    render(<OperationsPrototype studyName="Bhayli, Vadodara, India" isBhayli />);
    fireEvent.change(screen.getByLabelText("Watch threshold (cm)"), { target: { value: "60" } });
    fireEvent.change(screen.getByLabelText("Warning threshold (cm)"), { target: { value: "40" } });
    expect(screen.getByText("UNKNOWN")).toHaveTextContent("UNKNOWN");
    expect(screen.getByRole("alert")).toHaveTextContent("Warning threshold must be greater");
  });

  it("invalidates prior operator approval when thresholds are edited", () => {
    mockApi();
    render(<OperationsPrototype studyName="Bhayli, Vadodara, India" isBhayli />);
    const slider = screen.getByRole("slider", { name: "Synthetic water level reading" });
    fireEvent.change(slider, { target: { value: "50" } });
    const add = screen.getByRole("button", { name: "Add synthetic sample" });
    fireEvent.click(add);
    fireEvent.click(add);
    fireEvent.click(add);
    fireEvent.click(screen.getByRole("button", { name: "Acknowledge advisory" }));
    fireEvent.click(screen.getByRole("button", { name: "Record demo field check" }));
    fireEvent.change(screen.getByLabelText("Warning threshold (cm)"), { target: { value: "55" } });
    expect(screen.getByRole("button", { name: "Record demo field check" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Run Bhayli mapped-ford scenario" })).toBeDisabled();
  });

  it("publishes recomputed route geometry to the map and clears it on reset", async () => {
    const onScenarioResult = vi.fn();
    mockApi();
    render(
      <OperationsPrototype
        studyName="Bhayli, Vadodara, India"
        isBhayli
        onScenarioResult={onScenarioResult}
      />,
    );
    fireEvent.change(screen.getByRole("slider", { name: "Synthetic water level reading" }), { target: { value: "50" } });
    const add = screen.getByRole("button", { name: "Add synthetic sample" });
    fireEvent.click(add); fireEvent.click(add); fireEvent.click(add);
    fireEvent.click(screen.getByRole("button", { name: "Acknowledge advisory" }));
    fireEvent.click(screen.getByRole("button", { name: "Record demo field check" }));
    fireEvent.click(await screen.findByRole("button", { name: "Run Bhayli mapped-ford scenario" }));
    await waitFor(() => {
      expect(onScenarioResult).toHaveBeenCalledWith(
        expect.objectContaining({
          route_geometries: expect.objectContaining({ type: "FeatureCollection" }),
        }),
      );
    });
    fireEvent.click(screen.getByRole("button", { name: "Reset session" }));
    expect(onScenarioResult).toHaveBeenLastCalledWith(null);
  });

  it("surfaces a backend error instead of displaying archived fallback numbers", async () => {
    const fetchMock = mockApi();
    fetchMock.mockImplementation(async (input: RequestInfo | URL) => {
      if (String(input).endsWith("/api/network/scenarios")) {
        return new Response(JSON.stringify(scenarios), { status: 200, headers: { "Content-Type": "application/json" } });
      }
      return new Response(JSON.stringify({ detail: "Required input unavailable" }), { status: 503, headers: { "Content-Type": "application/json" } });
    });
    render(<OperationsPrototype studyName="Bhayli, Vadodara, India" isBhayli />);
    fireEvent.change(screen.getByRole("slider", { name: "Synthetic water level reading" }), { target: { value: "50" } });
    const add = screen.getByRole("button", { name: "Add synthetic sample" });
    fireEvent.click(add); fireEvent.click(add); fireEvent.click(add);
    fireEvent.click(screen.getByRole("button", { name: "Acknowledge advisory" }));
    fireEvent.click(screen.getByRole("button", { name: "Record demo field check" }));
    fireEvent.click(await screen.findByRole("button", { name: "Run Bhayli mapped-ford scenario" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("503");
    expect(screen.queryByText("2 / 2")).not.toBeInTheDocument();
  });
});
