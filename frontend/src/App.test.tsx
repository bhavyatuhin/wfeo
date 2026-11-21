import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";

// Leaflet needs a real browser layout engine; the map is not under test here.
vi.mock("./MapView", () => ({ default: () => <div data-testid="map" /> }));

// These stubs imitate OUR OWN /api/health contract for UI-state tests. They are not data.
const stubHealth = { status: "ok", service: "stub-service", version: "0.0.0", time_utc: "x" };

afterEach(() => vi.unstubAllGlobals());

describe("App", () => {
  it("shows the connected state when the backend answers", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, json: async () => stubHealth }));
    render(<App />);
    expect(await screen.findByText(/Connected: stub-service v0\.0\.0/)).toBeInTheDocument();
  });

  it("shows an actionable error when the backend is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("network down")));
    render(<App />);
    expect(await screen.findByRole("alert")).toHaveTextContent(/network down/);
    expect(screen.getByRole("alert")).toHaveTextContent(/make backend/);
  });

  it("shows an error on a non-OK HTTP response", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 500 }));
    render(<App />);
    expect(await screen.findByRole("alert")).toHaveTextContent(/HTTP 500/);
  });

  it("states that no study area or data is loaded yet", () => {
    vi.stubGlobal("fetch", vi.fn().mockReturnValue(new Promise(() => {})));
    render(<App />);
    expect(screen.getByText(/Not selected yet/)).toBeInTheDocument();
    expect(screen.getByText(/No data loaded/)).toBeInTheDocument();
    expect(screen.getByTestId("map")).toBeInTheDocument();
  });
});
