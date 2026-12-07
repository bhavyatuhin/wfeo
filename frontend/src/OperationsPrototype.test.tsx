import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import OperationsPrototype from "./OperationsPrototype";

describe("OperationsPrototype", () => {
  it("starts unknown and never treats missing readings as safe", () => {
    render(<OperationsPrototype studyName="Bhayli, Vadodara, India" isBhayli />);
    expect(screen.getByRole("status")).toHaveTextContent("UNKNOWN");
    expect(screen.getByText("No sample recorded in this session.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Acknowledge advisory" })).toBeDisabled();
  });

  it("requires three of five warning samples and human steps before the closure test", () => {
    render(<OperationsPrototype studyName="Bhayli, Vadodara, India" isBhayli />);
    const slider = screen.getByRole("slider", { name: "Synthetic water level reading" });
    fireEvent.change(slider, { target: { value: "50" } });
    const add = screen.getByRole("button", { name: "Add synthetic sample" });
    fireEvent.click(add);
    fireEvent.click(add);
    expect(screen.getByRole("status")).toHaveTextContent("UNKNOWN");
    fireEvent.click(add);
    expect(screen.getByRole("status")).toHaveTextContent("WARNING");
    fireEvent.click(screen.getByRole("button", { name: "Acknowledge advisory" }));
    fireEvent.click(screen.getByRole("button", { name: "Record demo field check" }));
    fireEvent.click(screen.getByRole("button", { name: "Show precomputed mapped-ford result" }));
    expect(screen.getAllByText("87 / 88")).toHaveLength(2);
    expect(screen.getByText(/\+105–275 m/)).toBeInTheDocument();
    expect(screen.getByText(/not observed flood evidence/i)).toBeInTheDocument();
    expect(screen.getByText("72,843 / 73,124")).toBeInTheDocument();
    expect(screen.getByText("83 / 73,124")).toBeInTheDocument();
  });

  it("shows unknown during sensor outage and keeps Savar results separate", () => {
    render(<OperationsPrototype studyName="Savar, Bangladesh" isBhayli={false} />);
    fireEvent.change(screen.getByRole("slider", { name: "Synthetic water level reading" }), { target: { value: "60" } });
    const add = screen.getByRole("button", { name: "Add synthetic sample" });
    fireEvent.click(add);
    fireEvent.click(add);
    fireEvent.click(add);
    expect(screen.getByRole("status")).toHaveTextContent("WARNING");
    fireEvent.click(screen.getByRole("button", { name: "Simulate sensor outage" }));
    expect(screen.getByRole("status")).toHaveTextContent("UNKNOWN");
    fireEvent.click(screen.getByRole("button", { name: "Restore demo feed" }));
    expect(screen.getByRole("status")).toHaveTextContent("UNKNOWN");
    expect(
      screen.getByRole("button", { name: "Show precomputed N5 segment result" }),
    ).toBeDisabled();
    expect(screen.queryByText(/mapped-ford closure/i)).not.toBeInTheDocument();
  });

  it("rejects invalid threshold ordering", () => {
    render(<OperationsPrototype studyName="Bhayli, Vadodara, India" isBhayli />);
    fireEvent.change(screen.getByLabelText("Watch threshold (cm)"), { target: { value: "60" } });
    fireEvent.change(screen.getByLabelText("Warning threshold (cm)"), { target: { value: "40" } });
    expect(screen.getByRole("status")).toHaveTextContent("UNKNOWN");
    expect(screen.getByRole("alert")).toHaveTextContent("Warning threshold must be greater");
  });
  it("invalidates prior operator approval when thresholds are edited", () => {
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
    expect(screen.getByRole("button", { name: "Show precomputed mapped-ford result" })).toBeDisabled();
  });

});
