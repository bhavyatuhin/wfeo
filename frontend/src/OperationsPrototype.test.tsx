import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import OperationsPrototype from "./OperationsPrototype";

afterEach(() => vi.unstubAllGlobals());

describe("OperationsPrototype", () => {
  it("starts unknown, explains static capabilities, and makes no backend requests", () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    render(<OperationsPrototype studyName="Savar, Bangladesh" isBhayli={false} />);

    expect(screen.getByText("UNKNOWN")).toBeInTheDocument();
    expect(screen.getByText("No sample recorded in this session.")).toBeInTheDocument();
    expect(screen.getByText(/does not contact a backend service/i)).toBeInTheDocument();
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
});
