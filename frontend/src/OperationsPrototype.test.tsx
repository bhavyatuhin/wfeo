import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import OperationsPrototype, { buildIncidentDecisionRecord } from "./OperationsPrototype";

function prepareReviewedWarning() {
  fireEvent.change(screen.getByRole("slider", { name: "Synthetic water level reading" }), { target: { value: "50" } });
  const add = screen.getByRole("button", { name: "Add synthetic sample" });
  fireEvent.click(add);
  fireEvent.click(add);
  fireEvent.click(add);
  fireEvent.click(screen.getByRole("button", { name: "Acknowledge advisory" }));
  fireEvent.click(screen.getByRole("button", { name: "Record demo field check" }));
}

afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

describe("OperationsPrototype", () => {
  it("starts unknown, exposes the explicit server action, and makes no backend requests", () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    render(<OperationsPrototype studyName="Savar, Bangladesh" isBhayli={false} />);

    expect(screen.getByText("UNKNOWN")).toBeInTheDocument();
    expect(screen.getByText("No sample recorded in this session.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run Savar N5 server scenario" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Acknowledge advisory" })).toBeDisabled();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("requires three warning samples and human verification before recording the field check", () => {
    render(<OperationsPrototype studyName="Bhayli, Vadodara, India" isBhayli />);

    const slider = screen.getByRole("slider", { name: "Synthetic water level reading" });
    fireEvent.change(slider, { target: { value: "50" } });
    const add = screen.getByRole("button", { name: "Add synthetic sample" });
    fireEvent.click(add);
    fireEvent.click(add);
    expect(screen.getByText("UNKNOWN")).toBeInTheDocument();
    fireEvent.click(add);

    expect(screen.getByText("WARNING")).toBeInTheDocument();
    const acknowledge = screen.getByRole("button", { name: "Acknowledge advisory" });
    expect(acknowledge).toBeEnabled();
    fireEvent.click(acknowledge);

    const fieldCheck = screen.getByRole("button", { name: "Record demo field check" });
    expect(fieldCheck).toBeEnabled();
    fireEvent.click(fieldCheck);
    expect(fieldCheck).toBeDisabled();
    expect(screen.getByText(/Field-check step completed in prototype/)).toBeInTheDocument();
  });

  it("shows UNKNOWN during a synthetic feed outage and restores without inventing samples", () => {
    render(<OperationsPrototype studyName="Savar, Bangladesh" isBhayli={false} />);
    fireEvent.change(screen.getByRole("slider", { name: "Synthetic water level reading" }), { target: { value: "60" } });
    const add = screen.getByRole("button", { name: "Add synthetic sample" });
    fireEvent.click(add);
    fireEvent.click(add);
    fireEvent.click(add);
    expect(screen.getByText("WARNING")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Simulate feed outage" }));
    expect(screen.getByText("UNKNOWN")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Restore demo feed" }));
    expect(screen.getByText("UNKNOWN")).toBeInTheDocument();
    expect(screen.getByText("No sample recorded in this session.")).toBeInTheDocument();
  });

  it("forces UNKNOWN for stale synthetic readings until a fresh sample is added", () => {
    render(<OperationsPrototype studyName="Savar, Bangladesh" isBhayli={false} />);
    const slider = screen.getByRole("slider", { name: "Synthetic water level reading" });
    fireEvent.change(slider, { target: { value: "50" } });
    const add = screen.getByRole("button", { name: "Add synthetic sample" });
    fireEvent.click(add);
    fireEvent.click(add);
    fireEvent.click(add);
    expect(screen.getByText("WARNING")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Acknowledge advisory" }));
    fireEvent.click(screen.getByRole("button", { name: "Record demo field check" }));

    fireEvent.click(screen.getByRole("button", { name: "Simulate stale reading" }));
    expect(screen.getByText("UNKNOWN")).toBeInTheDocument();
    expect(screen.getByText(/Latest synthetic reading marked stale/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Stale input · add a fresh sample/ })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Acknowledge advisory" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Record demo field check" })).toBeDisabled();

    fireEvent.click(add);
    expect(screen.getByText("WARNING")).toBeInTheDocument();
    expect(screen.getByText(/Latest synthetic reading · relative level only/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Acknowledge advisory" })).toBeEnabled();
  });

  it("rejects invalid threshold ordering", () => {
    render(<OperationsPrototype studyName="Bhayli, Vadodara, India" isBhayli />);
    fireEvent.change(screen.getByLabelText("Watch threshold (cm)"), { target: { value: "60" } });
    fireEvent.change(screen.getByLabelText("Warning threshold (cm)"), { target: { value: "40" } });
    expect(screen.getByText("UNKNOWN")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("Warning threshold must be greater");
  });

  it("invalidates operator approval when thresholds are edited", () => {
    render(<OperationsPrototype studyName="Bhayli, Vadodara, India" isBhayli />);
    fireEvent.change(screen.getByRole("slider", { name: "Synthetic water level reading" }), { target: { value: "50" } });
    const add = screen.getByRole("button", { name: "Add synthetic sample" });
    fireEvent.click(add);
    fireEvent.click(add);
    fireEvent.click(add);
    fireEvent.click(screen.getByRole("button", { name: "Acknowledge advisory" }));
    fireEvent.click(screen.getByRole("button", { name: "Record demo field check" }));

    fireEvent.change(screen.getByLabelText("Warning threshold (cm)"), { target: { value: "55" } });
    expect(screen.getByRole("button", { name: "Record demo field check" })).toBeDisabled();
  });

  it("resets the demonstration workflow without contacting a service", () => {
    const onScenarioResult = vi.fn();
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    render(<OperationsPrototype studyName="Savar, Bangladesh" isBhayli={false} onScenarioResult={onScenarioResult} />);

    fireEvent.change(screen.getByRole("slider", { name: "Synthetic water level reading" }), { target: { value: "50" } });
    const add = screen.getByRole("button", { name: "Add synthetic sample" });
    fireEvent.click(add);
    fireEvent.click(add);
    fireEvent.click(add);
    fireEvent.click(screen.getByRole("button", { name: "Acknowledge advisory" }));
    fireEvent.click(screen.getByRole("button", { name: "Record demo field check" }));
    fireEvent.click(screen.getByRole("button", { name: "Reset demonstration workflow" }));

    expect(screen.getByText("WARNING")).toBeInTheDocument();
    expect(screen.getByText(/Demonstration workflow reset/)).toBeInTheDocument();
    expect(screen.getByText("Field-check step is recorded").closest("div")).toHaveAttribute("data-done", "false");
    expect(onScenarioResult).toHaveBeenCalledWith(null);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("runs the committed scenario through the backend only after operator action", async () => {
    const result = {
      scenario_id: "savar_n5_2023",
      scenario_name: "Savar N5 reported-event segment",
      study_id: "savar",
      generated_utc: "2026-12-10T18:00:00Z",
      scenario_assumption: "Hypothetical full closure of the selected mapped road segment.",
      origin: { node_id: "123", snap_distance_m: 4, location_basis: "mapped event landmark proxy" },
      closure: { way_id: "384957857", directed_edges_removed: 1, physical_segments_removed: 1, total_removed_edge_length_m: 111.08, oneway_tags: ["yes"] },
      graph: { nodes: 5537, directed_edges: 11583, directed_edges_after_closure: 11582, skipped_road_features: 0, nodes_spread_over_1m: 0, maximum_node_coordinate_spread_m: 0 },
      facility_count: 95,
      directions: {
        origin_to_facility: { baseline_reachable: 95, closure_reachable: 95, newly_unreachable: 0, facilities_with_longer_routes: 30, median_detour_m_all_routes: 0, median_detour_m_affected_routes: 322.77, maximum_detour_m: 800 },
        facility_to_origin: { baseline_reachable: 93, closure_reachable: 93, newly_unreachable: 0, facilities_with_longer_routes: 0, median_detour_m_all_routes: 0, median_detour_m_affected_routes: null, maximum_detour_m: null },
      },
      routes: [{
        facility_id: "h1", facility_name: "North Clinic", facility_category: "clinic",
        facility_snap_distance_m: 18, facility_snap_method: "mapped_point",
        origin_to_facility_baseline_status: "reachable", origin_to_facility_baseline_distance_m: 1000,
        origin_to_facility_closure_status: "reachable", origin_to_facility_closure_distance_m: 1322.77,
        origin_to_facility_detour_m: 322.77, origin_to_facility_detour_percent: 32.277, origin_to_facility_effect: "longer",
        facility_to_origin_baseline_status: "reachable", facility_to_origin_baseline_distance_m: 1000,
        facility_to_origin_closure_status: "reachable", facility_to_origin_closure_distance_m: 1000,
        facility_to_origin_detour_m: 0, facility_to_origin_detour_percent: 0, facility_to_origin_effect: "unchanged_or_shorter",
      }],
      route_geometries: { type: "FeatureCollection", features: [] },
      limitations: ["Hypothetical road closure only.", "Network distance only; not travel time."],
      input_paths: {},
    };
    const fetchMock = vi.fn()
      .mockResolvedValueOnce({ ok: true, json: async () => ({ scenarios: [{ scenario_id: "savar_n5_2023", available: true, missing_inputs: [] }] }) })
      .mockResolvedValueOnce({ ok: true, json: async () => result });
    vi.stubGlobal("fetch", fetchMock);

    render(<OperationsPrototype studyName="Savar, Bangladesh" isBhayli={false} apiBase="https://api.example.test" />);
    expect(fetchMock).not.toHaveBeenCalled();
    prepareReviewedWarning();
    expect(screen.getByRole("button", { name: "Run Savar N5 server scenario" })).toBeEnabled();
    fireEvent.click(screen.getByRole("button", { name: "Run Savar N5 server scenario" }));

    expect(await screen.findByText(/Server recomputation complete/)).toBeInTheDocument();
    expect(screen.getByText(/95 mapped facilities/)).toBeInTheDocument();
    expect(screen.getByText(/30 longer routes/)).toBeInTheDocument();
    expect(screen.getByText(/Hypothetical road closure only/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Download full server JSON" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Download facility impact CSV" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Download incident decision record" })).toBeInTheDocument();
    const exportedBlobs: Blob[] = [];
    const createObjectURL = vi.fn((blob: Blob) => {
      exportedBlobs.push(blob);
      return `blob:server-result-${exportedBlobs.length}`;
    });
    const revokeObjectURL = vi.fn();
    vi.stubGlobal("URL", { createObjectURL, revokeObjectURL });
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);

    fireEvent.click(screen.getByRole("button", { name: "Download facility impact CSV" }));
    expect(createObjectURL).toHaveBeenCalledTimes(1);
    const csv = await exportedBlobs[0].text();
    expect(csv).toContain('"facility_name"');
    expect(csv).toContain('"North Clinic"');
    expect(csv).toContain('"322.77"');

    fireEvent.click(screen.getByRole("button", { name: "Download full server JSON" }));
    expect(createObjectURL).toHaveBeenCalledTimes(2);
    const json = JSON.parse(await exportedBlobs[1].text());
    expect(json.scenario_id).toBe("savar_n5_2023");
    expect(json.route_geometries.type).toBe("FeatureCollection");

    fireEvent.click(screen.getByRole("button", { name: "Download incident decision record" }));
    expect(createObjectURL).toHaveBeenCalledTimes(3);
    const decisionRecord = JSON.parse(await exportedBlobs[2].text());
    expect(decisionRecord.evidence_class).toBe("synthetic");
    expect(decisionRecord.live_sensor_connected).toBe(false);
    expect(decisionRecord.operator_acknowledged).toBe(true);
    expect(decisionRecord.demo_field_check_recorded).toBe(true);
    expect(decisionRecord.network_scenario.scenario_id).toBe("savar_n5_2023");
    expect(decisionRecord.limitations).toContain("The selected network scenario is a fixed hypothetical closure and is not inferred from sensor readings.");

    fireEvent.click(screen.getByText(/Facility route matrix/));
    expect(screen.getByText("North Clinic")).toBeInTheDocument();
    fireEvent.change(screen.getByRole("searchbox", { name: "Search server facility results" }), { target: { value: "not-a-facility" } });
    expect(screen.queryByText("North Clinic")).not.toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(fetchMock.mock.calls[0][0]).toBe("https://api.example.test/api/network/scenarios");
    expect(fetchMock.mock.calls[1][0]).toBe("https://api.example.test/api/network/scenarios/savar_n5_2023/run");

    fireEvent.click(screen.getByRole("button", { name: "Add synthetic sample" }));
    expect(screen.queryByLabelText("Server-side network scenario result")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run Savar N5 server scenario" })).toBeDisabled();
  });

  it("aborts an in-flight scenario and clears results when the study area changes", () => {
    const fetchMock = vi.fn((_input: RequestInfo | URL, _init?: RequestInit) => new Promise<Response>(() => undefined));
    vi.stubGlobal("fetch", fetchMock);
    const { rerender } = render(<OperationsPrototype studyName="Savar, Bangladesh" isBhayli={false} />);
    prepareReviewedWarning();
    fireEvent.click(screen.getByRole("button", { name: "Run Savar N5 server scenario" }));
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const signal = fetchMock.mock.calls[0][1]?.signal as AbortSignal;
    expect(signal.aborted).toBe(false);

    rerender(<OperationsPrototype studyName="Bhayli, Vadodara, India" isBhayli />);
    expect(signal.aborted).toBe(true);
    expect(screen.getByRole("button", { name: "Run Bhayli ford server scenario" })).toBeDisabled();
    expect(screen.queryByLabelText("Server-side network scenario result")).not.toBeInTheDocument();
  });

  it("shows backend network failure without falling back to archived scenario results", async () => {
    const fetchMock = vi.fn().mockRejectedValue(new Error("Failed to fetch"));
    vi.stubGlobal("fetch", fetchMock);
    render(<OperationsPrototype studyName="Savar, Bangladesh" isBhayli={false} />);
    prepareReviewedWarning();
    fireEvent.click(screen.getByRole("button", { name: "Run Savar N5 server scenario" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/Failed to fetch/);
    expect(screen.queryByLabelText("Server-side network scenario result")).not.toBeInTheDocument();
    expect(screen.queryByText(/No server scenario has been run/)).not.toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("reports unavailable backend inputs without presenting a scenario result", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ scenarios: [{ scenario_id: "bhayli_ford", available: false, missing_inputs: ["roads.geojson"] }] }),
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<OperationsPrototype studyName="Bhayli, Vadodara, India" isBhayli />);
    prepareReviewedWarning();
    fireEvent.click(screen.getByRole("button", { name: "Run Bhayli ford server scenario" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/Scenario inputs are unavailable/);
    expect(screen.queryByLabelText("Server-side network scenario result")).not.toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });


describe("incident decision record", () => {
  it("preserves synthetic provenance and does not represent a demo check as a real inspection", () => {
    const record = buildIncidentDecisionRecord({
      studyId: "savar", generatedUtc: "2026-12-11T12:00:00Z", samplesCm: [50, 50, 50],
      watchThresholdCm: 30, warningThresholdCm: 45, alertState: "warning",
      operatorAcknowledged: true, demoFieldCheckRecorded: true, scenarioResult: null,
    });
    expect(record.evidence_class).toBe("synthetic");
    expect(record.live_sensor_connected).toBe(false);
    expect(record.demo_field_check_recorded).toBe(true);
    expect(record.network_scenario).toBeNull();
    expect(record.limitations).toHaveLength(4);
  });
});

});