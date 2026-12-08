import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import {
  afterEach,
  describe,
  expect,
  it,
  vi,
} from "vitest";
import App from "./App";

const emptyDatasetList = {
  datasets: [],
  skipped_manifests: [],
  hint: null,
};

const dualDatasetList = {
  datasets: [
    {
      study_id: "savar",
      candidate_id: "savar",
      name: "Savar, Bangladesh",
      country: "Bangladesh",
      run_id: "local-processed",
      run_ids: ["local-processed"],
      data_origin: "derived",
      retrieved_utc: "2026-12-02T05:43:35+00:00",
      study_area_km2: 14.0,
      metric_crs: "EPSG:32646",
      center_lat_lng: [23.84713, 90.25718],
      bbox_wsen: [90.236, 23.828, 90.278, 23.866],
      integrity: "partial",
      integrity_errors: [],
      domain_availability: {
        boundary: true,
        terrain: true,
        hydrology: true,
        transport_network: false,
        essential_facilities: false,
        susceptibility_indicators: false,
        road_exposure: false,
        network_resilience: false,
        healthcare_accessibility: false,
      },
      domain_integrity: {
        boundary: "ok",
        terrain: "ok",
        hydrology: "ok",
        transport_network: "missing",
      },
      available_layers: ["study-area", "waterways", "waterbodies"],
      layer_integrity: {
        "study-area": "ok",
        waterways: "ok",
        waterbodies: "ok",
        roads: "missing",
        intersections: "missing",
        facilities: "missing",
      },
      layer_feature_counts: { "study-area": 1, waterways: 7, waterbodies: 84 },
      unavailable_layers: {
        roads: "Transport network road edges have not been processed for 'savar' yet.",
        intersections: "Transport network road nodes have not been processed for 'savar' yet.",
        facilities: "Essential healthcare facilities have not been processed for 'savar' yet.",
      },
      malformed_layers: {},
    },
    {
      study_id: "bhayli",
      candidate_id: "bhayli",
      name: "Bhayli, Vadodara, India",
      country: "India",
      run_id: "local-processed",
      run_ids: ["local-processed"],
      data_origin: "derived",
      retrieved_utc: "2026-12-02T05:43:41+00:00",
      study_area_km2: 14.0,
      metric_crs: "EPSG:32643",
      center_lat_lng: [22.29052, 73.12697],
      bbox_wsen: [73.106, 22.271, 73.147, 22.310],
      integrity: "ok",
      integrity_errors: [],
      domain_availability: {
        boundary: true,
        terrain: true,
        hydrology: true,
        transport_network: true,
        essential_facilities: true,
        susceptibility_indicators: true,
        road_exposure: true,
        network_resilience: true,
        healthcare_accessibility: true,
      },
      domain_integrity: {
        boundary: "ok",
        terrain: "ok",
        hydrology: "empty",
        transport_network: "ok",
      },
      available_layers: ["study-area", "roads", "intersections", "facilities", "waterways", "waterbodies"],
      layer_integrity: {
        "study-area": "ok",
        roads: "ok",
        intersections: "ok",
        facilities: "ok",
        waterways: "empty",
        waterbodies: "ok",
      },
      layer_feature_counts: {
        "study-area": 1,
        roads: 6148,
        intersections: 5333,
        facilities: 12,
        waterways: 0,
        waterbodies: 2,
      },
      unavailable_layers: {},
      malformed_layers: {},
    },
  ],
  skipped_manifests: [],
  hint: null,
};

function summaryFor(studyId: string) {
  if (studyId === "bhayli") {
    return {
      study_id: "bhayli",
      name: "Bhayli, Vadodara, India",
      country: "India",
      data_origin: "derived",
      banner: null,
      acquisition: { retrieved_utc: "2026-12-02T05:43:41+00:00" },
      coverage: {
        study_area_km2: 14.0,
        study_bbox_wsen: [73.106, 22.271, 73.147, 22.310],
        center_lat_lng: [22.29052, 73.12697],
        metric_crs: "EPSG:32643",
      },
      domain_availability: dualDatasetList.datasets[1].domain_availability,
      domain_integrity: dualDatasetList.datasets[1].domain_integrity,
      counts: {
        study_area: {
          road_segments: 6148,
          total_road_length_km: 200.691,
          intersections: 5333,
          facilities_total: 12,
          connected_components: 16,
          largest_component_share: 0.99098,
          waterways_count: 0,
          waterbodies_count: 2,
        },
      },
      integrity: { status: "ok" },
      verification: { status: "match" },
      warnings: [],
      limitations: [
        "Counts represent mapped OSM road records, not a verified complete road inventory.",
        "The closure scenarios are hypothetical stress tests, not observed events.",
      ],
    };
  }
  return {
    study_id: "savar",
    name: "Savar, Bangladesh",
    country: "Bangladesh",
    data_origin: "derived",
    banner: "Partial local dataset for Savar, Bangladesh.",
    acquisition: { retrieved_utc: "2026-12-02T05:43:35+00:00" },
    coverage: {
      study_area_km2: 14.0,
      study_bbox_wsen: [90.236, 23.828, 90.278, 23.866],
      center_lat_lng: [23.84713, 90.25718],
      metric_crs: "EPSG:32646",
    },
    domain_availability: dualDatasetList.datasets[0].domain_availability,
    domain_integrity: dualDatasetList.datasets[0].domain_integrity,
    counts: {
      study_area: {
        road_segments: null,
        total_road_length_km: null,
        intersections: null,
        facilities_total: null,
        connected_components: null,
        largest_component_share: null,
        waterways_count: 7,
        waterbodies_count: 84,
      },
    },
    integrity: { status: "partial" },
    verification: { status: "partial" },
    warnings: [],
    limitations: [
      "OSM features are volunteered mapped records and may be incomplete.",
    ],
  };
}

function mockResponse(
  body: unknown,
  status = 200,
) {
  return {
    ok: status >= 200 && status < 300,
    status,
    statusText: status === 500 ? "Internal Server Error" : status === 422 ? "Unprocessable Content" : status === 404 ? "Not Found" : "OK",
    json: vi.fn().mockResolvedValue(body),
  };
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();


});

describe("App", () => {
  it("starts ready from committed GitHub data without checking a backend", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      mockResponse({ type: "FeatureCollection", features: [] }),
    );
    vi.stubGlobal("fetch", fetchMock);

    render(<App />);

    expect(await screen.findByRole("status")).toHaveTextContent("Workspace ready · GitHub data");
    const studySelect = (await screen.findByLabelText("Study region")) as HTMLSelectElement;
    await waitFor(() => expect(studySelect.value).toBe("savar"));
    expect(Array.from(studySelect.options).map((option) => option.text)).toEqual([
      "Savar, Bangladesh",
      "Bhayli, Vadodara, India",
    ]);
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining("savar_study_area.geojson"),
        expect.anything(),
      );
    });
    expect(fetchMock).not.toHaveBeenCalledWith("/api/health", expect.anything());
    expect(fetchMock).not.toHaveBeenCalledWith("/api/datasets", expect.anything());
  });

  it("switches between Savar and Bhayli using committed GeoJSON files", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      mockResponse({ type: "FeatureCollection", features: [] }),
    );
    vi.stubGlobal("fetch", fetchMock);

    render(<App />);

    const studySelect = (await screen.findByLabelText("Study region")) as HTMLSelectElement;
    await waitFor(() => expect(studySelect.value).toBe("savar"));
    fireEvent.change(studySelect, { target: { value: "bhayli" } });

    await waitFor(() => expect(studySelect.value).toBe("bhayli"));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining("bhayli_roads_buffer_2km.geojson"),
        expect.anything(),
      );
    });
    expect(await screen.findByRole("status")).toHaveTextContent("Workspace ready · GitHub data");
  });

  it("loads the Savar reported road-waterlogging evidence as a separate map layer", async () => {
    const fetchMock = vi.fn().mockImplementation((input: string) => {
      if (input.endsWith("/api/health")) return Promise.resolve(mockResponse({ status: "ok" }));
      if (input.endsWith("/api/datasets")) return Promise.resolve(mockResponse(dualDatasetList));
      if (input.includes("/api/datasets/savar/summary")) return Promise.resolve(mockResponse(summaryFor("savar")));
      if (input.includes("/api/datasets/") && input.includes("/layers/")) {
        return Promise.resolve(mockResponse({ type: "FeatureCollection", features: [] }));
      }
      if (input === "/data/savar_reported_waterlogging_evidence_2023.geojson") {
        return Promise.resolve(mockResponse({
          type: "FeatureCollection",
          features: [
            { type: "Feature", properties: { feature_role: "reported_event_landmark_reference" }, geometry: { type: "Point", coordinates: [90.25786, 23.85056] } },
            { type: "Feature", properties: { feature_role: "nearest_mapped_road_reference" }, geometry: { type: "Point", coordinates: [90.25839, 23.8504] } },
            { type: "Feature", properties: { feature_role: "nearest_osm_road_edge" }, geometry: { type: "LineString", coordinates: [[90.25834, 23.85025], [90.25868, 23.8512]] } },
          ],
        }));
      }
      return Promise.resolve(mockResponse({ detail: "Not found" }, 404));
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<App />);

    const layerLabel = await screen.findByText("Reported road waterlogging (2023)");
    const row = layerLabel.closest("label") as HTMLElement;
    const checkbox = within(row).getByRole("checkbox");
    await waitFor(() => expect(checkbox).toBeEnabled());

    fireEvent.click(checkbox);

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith("/data/savar_reported_waterlogging_evidence_2023.geojson", { signal: undefined });
      expect(within(row).getByText("Loaded · 3 features")).toBeInTheDocument();
    });
  });


  it("loads the Bhayli TP-3 and TP-4 reported waterlogging context separately from confirmed flood evidence", async () => {
    const fetchMock = vi.fn().mockImplementation((input: string) => {
      if (input.endsWith("/api/health")) return Promise.resolve(mockResponse({ status: "ok" }));
      if (input.endsWith("/api/datasets")) return Promise.resolve(mockResponse(dualDatasetList));
      if (input.includes("/api/datasets/savar/summary")) return Promise.resolve(mockResponse(summaryFor("savar")));
      if (input.includes("/api/datasets/bhayli/summary")) return Promise.resolve(mockResponse(summaryFor("bhayli")));
      if (input.includes("/api/datasets/") && input.includes("/layers/")) {
        return Promise.resolve(mockResponse({ type: "FeatureCollection", features: [] }));
      }
      if (input === "/data/bhayli_tp3_tp4_waterlogging_context_2019.geojson") {
        return Promise.resolve(mockResponse({
          type: "FeatureCollection",
          features: Array.from({ length: 7 }, (_, i) => ({
            type: "Feature",
            properties: { feature_role: i < 2 ? "area_report_anchor" : "nearby_road_candidate", not_confirmed_flooded: i >= 2 },
            geometry: i < 2
              ? { type: "Point", coordinates: [73.13, 22.28] }
              : { type: "LineString", coordinates: [[73.13, 22.28], [73.1301, 22.2801]] },
          })),
        }));
      }
      return Promise.resolve(mockResponse({ detail: "Not found" }, 404));
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<App />);

    const select = await screen.findByLabelText("Study region");
    await waitFor(() => expect(Array.from((select as HTMLSelectElement).options).map((option) => option.text)).toContain("Bhayli, Vadodara, India"));
    fireEvent.change(select, { target: { value: "bhayli" } });
    expect(await screen.findByText("India")).toBeInTheDocument();

    const layerLabel = await screen.findByText("Bhayli TP-3/TP-4 waterlogging context (2019)");
    const row = layerLabel.closest("label") as HTMLElement;
    const checkbox = within(row).getByRole("checkbox");
    await waitFor(() => expect(checkbox).toBeEnabled());

    fireEvent.click(checkbox);

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith("/data/bhayli_tp3_tp4_waterlogging_context_2019.geojson", { signal: undefined });
      expect(within(row).getByText("Loaded · 7 features")).toBeInTheDocument();
    });
  });

});
