import { useEffect, useMemo, useRef, useState } from "react";
import { fetchNetworkScenarios, runNetworkScenario, type NetworkScenarioResult } from "./api";

type AlertState = "unknown" | "normal" | "watch" | "warning";

type Props = {
  studyName: string;
  isBhayli: boolean;
  apiBase?: string;
  onScenarioResult?: (result: null) => void;
};

function classify(samples: number[], watch: number, warning: number): AlertState {
  const recent = samples.slice(-5);
  if (recent.length < 3) return "unknown";
  const warningHits = recent.filter((value) => value >= warning).length;
  const watchHits = recent.filter((value) => value >= watch).length;
  if (warningHits >= 3) return "warning";
  if (watchHits >= 3) return "watch";
  return "normal";
}


export function buildIncidentDecisionRecord(input: {
  studyId: "savar" | "bhayli";
  generatedUtc: string;
  samplesCm: number[];
  watchThresholdCm: number;
  warningThresholdCm: number;
  alertState: AlertState;
  operatorAcknowledged: boolean;
  demoFieldCheckRecorded: boolean;
  scenarioResult: NetworkScenarioResult | null;
}) {
  return {
    schema_version: 1,
    generated_utc: input.generatedUtc,
    study_id: input.studyId,
    evidence_class: "synthetic",
    input_provenance: "synthetic_manual_demo_input",
    live_sensor_connected: false,
    water_level_samples_cm: input.samplesCm,
    thresholds_cm: {
      watch: input.watchThresholdCm,
      warning: input.warningThresholdCm,
    },
    alert_state: input.alertState,
    operator_acknowledged: input.operatorAcknowledged,
    demo_field_check_recorded: input.demoFieldCheckRecorded,
    network_scenario: input.scenarioResult
      ? {
          scenario_id: input.scenarioResult.scenario_id,
          scenario_assumption: input.scenarioResult.scenario_assumption,
          generated_utc: input.scenarioResult.generated_utc,
          physical_segments_removed: input.scenarioResult.closure.physical_segments_removed,
          facility_count: input.scenarioResult.facility_count,
        }
      : null,
    network_result: input.scenarioResult,
    limitations: [
      "All water-level samples are synthetic manual test inputs, not sensor observations.",
      "The demo field-check flag records a software workflow step, not a real inspection.",
      "The selected network scenario is a fixed hypothetical closure and is not inferred from sensor readings.",
      "No real road status, public warning, or authority decision is changed.",
    ],
  };
}

export default function OperationsPrototype({ studyName, isBhayli, apiBase = "", onScenarioResult }: Props) {
  const [reading, setReading] = useState(18);
  const [watchThreshold, setWatchThreshold] = useState(30);
  const [warningThreshold, setWarningThreshold] = useState(45);
  const [samples, setSamples] = useState<number[]>([]);
  const [sensorAvailable, setSensorAvailable] = useState(true);
  const [staleInput, setStaleInput] = useState(false);
  const [reviewed, setReviewed] = useState(false);
  const [fieldChecked, setFieldChecked] = useState(false);
  const [serverRunning, setServerRunning] = useState(false);
  const [serverError, setServerError] = useState<string | null>(null);
  const [serverResult, setServerResult] = useState<NetworkScenarioResult | null>(null);
  const [serverFacilitySearch, setServerFacilitySearch] = useState("");
  const serverRequestRef = useRef<AbortController | null>(null);

  useEffect(() => {
    serverRequestRef.current?.abort();
    serverRequestRef.current = null;
    setServerRunning(false);
    setServerError(null);
    setServerResult(null);
    setServerFacilitySearch("");
    setSamples([]);
    setStaleInput(false);
    setReviewed(false);
    setFieldChecked(false);
    return () => {
      serverRequestRef.current?.abort();
      serverRequestRef.current = null;
    };
  }, [isBhayli, apiBase]);
  const [log, setLog] = useState<string[]>([
    "Prototype session opened · synthetic input only · no live device connected",
  ]);

  const thresholdsValid =
    Number.isFinite(watchThreshold) &&
    Number.isFinite(warningThreshold) &&
    watchThreshold >= 0 &&
    warningThreshold > watchThreshold;
  const alertState = useMemo(
    () =>
      !sensorAvailable || staleInput || !thresholdsValid
        ? "unknown"
        : classify(samples, watchThreshold, warningThreshold),
    [samples, sensorAvailable, staleInput, thresholdsValid, watchThreshold, warningThreshold],
  );
  const lastReading = samples.length ? samples[samples.length - 1] : null;
  function clearScenarioResult() {
    setServerResult(null);
    setServerError(null);
    onScenarioResult?.(null);
  }

  function addLog(message: string) {
    const actionTime = new Date().toLocaleTimeString();
    setLog((current) => [`${actionTime} · ${message}`, ...current].slice(0, 8));
  }

  function addSample() {
    if (!sensorAvailable || !thresholdsValid) return;
    setSamples((current) => [...current, reading].slice(-20));
    setStaleInput(false);
    setReviewed(false);
    setFieldChecked(false);
    clearScenarioResult();
    addLog(`Synthetic water-level sample recorded · ${reading} cm`);
  }

  function simulateStaleInput() {
    if (!sensorAvailable || samples.length === 0 || staleInput) return;
    setStaleInput(true);
    setReviewed(false);
    setFieldChecked(false);
    clearScenarioResult();
    addLog("Synthetic sample marked stale · state becomes UNKNOWN until a fresh sample arrives");
  }

  function acknowledge() {
    setReviewed(true);
    addLog("Operator acknowledged advisory · demonstration only");
  }

  function completeFieldCheck() {
    setFieldChecked(true);
    addLog("Field-check step completed in prototype · not a real inspection");
  }

  async function runReproducibleScenario() {
    if (serverRunning || !reviewed || !fieldChecked || !["watch", "warning"].includes(alertState)) return;
    const controller = new AbortController();
    serverRequestRef.current?.abort();
    serverRequestRef.current = controller;
    setServerRunning(true);
    setServerError(null);
    setServerResult(null);
    const scenarioId = isBhayli ? "bhayli_ford" : "savar_n5_2023";
    try {
      const catalog = await fetchNetworkScenarios(apiBase, controller.signal);
      const scenario = catalog.scenarios.find((item) => item.scenario_id === scenarioId);
      if (!scenario) throw new Error(`The backend does not advertise scenario "${scenarioId}".`);
      if (!scenario.available) {
        throw new Error(`Scenario inputs are unavailable: ${scenario.missing_inputs.join(", ") || "required files missing"}`);
      }
      const result = await runNetworkScenario(scenarioId, apiBase, controller.signal);
      if (controller.signal.aborted) return;
      setServerResult(result);
      addLog(`Backend recomputation completed · ${result.facility_count} mapped facilities · ${result.closure.physical_segments_removed} physical segment(s) removed in hypothetical scenario`);
    } catch (error) {
      if (controller.signal.aborted) return;
      const message = error instanceof Error ? error.message : "Unknown backend error.";
      setServerError(message);
      addLog(`Backend scenario unavailable · ${message}`);
    } finally {
      if (serverRequestRef.current === controller) {
        serverRequestRef.current = null;
        setServerRunning(false);
      }
    }
  }

  function downloadIncidentDecisionRecord() {
    const record = buildIncidentDecisionRecord({
      studyId: isBhayli ? "bhayli" : "savar",
      generatedUtc: new Date().toISOString(),
      samplesCm: samples.slice(-5),
      watchThresholdCm: watchThreshold,
      warningThresholdCm: warningThreshold,
      alertState,
      operatorAcknowledged: reviewed,
      demoFieldCheckRecorded: fieldChecked,
      scenarioResult: serverResult,
    });
    const blob = new Blob([JSON.stringify(record, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `r-access-${record.study_id}-synthetic-incident-decision-record.json`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => { if (typeof URL.revokeObjectURL === "function") URL.revokeObjectURL(url); }, 1000);
  }

  function downloadServerResult(format: "json" | "csv") {
    if (!serverResult) return;
    const quote = (value: unknown) => `"${String(value ?? "").replace(/"/g, '""')}"`;
    let body: string;
    let mime: string;
    let extension: string;
    if (format === "json") {
      body = JSON.stringify(serverResult, null, 2);
      mime = "application/json";
      extension = "json";
    } else {
      const headers = [
        "facility_id", "facility_name", "facility_category", "facility_snap_distance_m", "facility_snap_method",
        "origin_to_facility_baseline_status", "origin_to_facility_baseline_distance_m",
        "origin_to_facility_closure_status", "origin_to_facility_closure_distance_m",
        "origin_to_facility_detour_m", "origin_to_facility_detour_percent", "origin_to_facility_effect",
        "facility_to_origin_baseline_status", "facility_to_origin_baseline_distance_m",
        "facility_to_origin_closure_status", "facility_to_origin_closure_distance_m",
        "facility_to_origin_detour_m", "facility_to_origin_detour_percent", "facility_to_origin_effect",
      ];
      const rows = serverResult.routes.map((route) => [
        route.facility_id, route.facility_name, route.facility_category, route.facility_snap_distance_m, route.facility_snap_method,
        route.origin_to_facility_baseline_status, route.origin_to_facility_baseline_distance_m,
        route.origin_to_facility_closure_status, route.origin_to_facility_closure_distance_m,
        route.origin_to_facility_detour_m, route.origin_to_facility_detour_percent, route.origin_to_facility_effect,
        route.facility_to_origin_baseline_status, route.facility_to_origin_baseline_distance_m,
        route.facility_to_origin_closure_status, route.facility_to_origin_closure_distance_m,
        route.facility_to_origin_detour_m, route.facility_to_origin_detour_percent, route.facility_to_origin_effect,
      ]);
      body = [headers, ...rows].map((row) => row.map(quote).join(",")).join("\r\n");
      mime = "text/csv;charset=utf-8";
      extension = "csv";
    }
    const blob = new Blob([body], { type: mime });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `r-access-${serverResult.study_id}-${serverResult.scenario_id}-server-results.${extension}`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => { if (typeof URL.revokeObjectURL === "function") URL.revokeObjectURL(url); }, 1000);
  }

  function completeRecovery() {
    setFieldChecked(false);
    setReviewed(false);
    clearScenarioResult();
    addLog("Demonstration workflow reset · no real road status changed");
  }

  function toggleSensor() {
    if (!sensorAvailable) setSamples([]);
    setStaleInput(false);
    setSensorAvailable((available) => !available);
    setReviewed(false);
    setFieldChecked(false);
    clearScenarioResult();
    addLog(sensorAvailable ? "Synthetic feed interrupted · status becomes UNKNOWN" : "Synthetic demo feed restored");
  }

  const stateLabel: Record<AlertState, string> = {
    unknown: "UNKNOWN",
    normal: "NORMAL",
    watch: "WATCH",
    warning: "WARNING",
  };

  return (
    <section className="ops-workspace" aria-label="R-ACCESS incident operations prototype">
      <div className="ops-banner">
        <span className="ops-demo-dot" />
        <div>
          <strong>DEMONSTRATION MODE · SYNTHETIC INPUTS</strong>
          <p>No live sensor is connected. No real road status or public warning is changed by this prototype.</p>
        </div>
      </div>

      <div className="ops-heading">
        <div>
          <p className="ops-eyebrow">R-ACCESS / INCIDENT WORKFLOW</p>
          <h2>From water-level signal to access continuity</h2>
          <p>{studyName} · A human-supervised operational sequence</p>
        </div>
        <span className="ops-state" data-state={alertState} role="status">
          <i />
          {stateLabel[alertState]}
        </span>
      </div>

      <div className="ops-grid">
        <article className="ops-card ops-sensor">
          <div className="ops-card-head">
            <div><span className="ops-step">01 / MONITOR</span><h3>Water-level input</h3></div>
            <span className="ops-tag">SIMULATED</span>
          </div>
          <div className="ops-reading"><strong>{lastReading === null ? "—" : lastReading.toFixed(0)}</strong><span>cm</span></div>
          <p className="ops-muted">{lastReading === null ? "No sample recorded in this session." : staleInput ? "Latest synthetic reading marked stale · UNKNOWN" : "Latest synthetic reading · relative level only"}</p>
          <label className="ops-field">
            <span>Test reading <b>{reading} cm</b></span>
            <input aria-label="Synthetic water level reading" type="range" min="0" max="100" step="1" value={reading} onChange={(event) => setReading(Number(event.target.value))} />
          </label>
          <button className="ops-primary" type="button" onClick={addSample} disabled={!sensorAvailable || !thresholdsValid}>Add synthetic sample</button>
          <button className="ops-secondary" type="button" onClick={toggleSensor}>{sensorAvailable ? "Simulate feed outage" : "Restore demo feed"}</button>
          <button className="ops-secondary" type="button" onClick={simulateStaleInput} disabled={!sensorAvailable || samples.length === 0 || staleInput}>{staleInput ? "Stale input · add a fresh sample" : "Simulate stale reading"}</button>
          <div className="ops-sample-meta"><span>Samples in rolling window</span><strong>{samples.slice(-5).length} / 5</strong></div>
        </article>

        <article className="ops-card">
          <div className="ops-card-head">
            <div><span className="ops-step">02 / INTERPRET</span><h3>Alert configuration</h3></div>
            <span className="ops-tag ops-tag-warn">NOT CALIBRATED</span>
          </div>
          <p className="ops-muted">Illustrative thresholds for software testing only. A surveyed road datum and authority-approved safe-passage criteria are required before deployment.</p>
          <div className="ops-thresholds">
            <label className="ops-field"><span>Watch threshold (cm)</span><input type="number" min="0" max="99" value={watchThreshold} onChange={(event) => { setWatchThreshold(Number(event.target.value)); setReviewed(false); setFieldChecked(false); clearScenarioResult(); }} /></label>
            <label className="ops-field"><span>Warning threshold (cm)</span><input type="number" min="1" max="100" value={warningThreshold} onChange={(event) => { setWarningThreshold(Number(event.target.value)); setReviewed(false); setFieldChecked(false); clearScenarioResult(); }} /></label>
          </div>
          {!thresholdsValid && <p className="ops-error" role="alert">Warning threshold must be greater than the watch threshold. Alert state is UNKNOWN.</p>}
          <div className="ops-rule"><strong>Minimum 3 valid samples · 3 of the last 5</strong><span>are required to classify Watch or Warning. Fewer samples or stale data means UNKNOWN, never safe.</span></div>
          <div className="ops-sample-strip" aria-label="Recent synthetic samples">
            {samples.slice(-5).map((sample, index) => <span key={`${samples.length - 5 + index}-${sample}`} data-level={sample >= warningThreshold ? "warning" : sample >= watchThreshold ? "watch" : "normal"}>{sample}</span>)}
            {samples.length === 0 && <span className="ops-empty-sample">Awaiting test samples</span>}
          </div>
        </article>

        <article className="ops-card ops-action">
          <div className="ops-card-head">
            <div><span className="ops-step">03 / VERIFY</span><h3>Human review</h3></div>
            <span className="ops-tag">AUTHORITY CONTROL</span>
          </div>
          <p className="ops-muted">Sensor thresholds create an advisory, not a road closure. A designated person must review the signal and verify conditions on site.</p>
          <div className="ops-checklist">
            <div data-done={reviewed}><i>{reviewed ? "✓" : "1"}</i><span>Operator reviews alert and data quality</span></div>
            <div data-done={fieldChecked}><i>{fieldChecked ? "✓" : "2"}</i><span>Field-check step is recorded</span></div>
            
          </div>
          <button className="ops-primary" type="button" onClick={acknowledge} disabled={alertState === "normal" || alertState === "unknown" || reviewed}>Acknowledge advisory</button>
          <button className="ops-secondary" type="button" onClick={completeFieldCheck} disabled={!reviewed || fieldChecked}>Record demo field check</button>
        </article>

        <article className="ops-card ops-network">
          <div className="ops-card-head">
            <div><span className="ops-step">04 / PRESERVE ACCESS</span><h3>Road-network response</h3></div>
            <span className="ops-tag">BACKEND RECOMPUTATION</span>
          </div>
          <p className="ops-muted">After a Watch/Warning advisory is acknowledged and the demo field-check step is recorded, run the committed study scenario through FastAPI. This gates the workflow on human review; the fixed hypothetical closure is not inferred from the synthetic readings and does not change a real road status.</p>
          <button className="ops-primary" type="button" onClick={runReproducibleScenario} disabled={serverRunning || !reviewed || !fieldChecked || (alertState !== "watch" && alertState !== "warning")}>
            {serverRunning ? "Recomputing network…" : `Run ${isBhayli ? "Bhayli ford" : "Savar N5"} server scenario`}
          </button>
          {serverError && <p className="ops-error" role="alert">Backend scenario could not run: {serverError}. Check the API service and VITE_API_URL configuration.</p>}
          {serverResult && <div className="ops-placeholder ops-server-result" role="status" aria-label="Server-side network scenario result">
            <strong>Server recomputation complete · {new Date(serverResult.generated_utc).toLocaleString()}</strong>
            <span>Graph: {serverResult.graph.nodes.toLocaleString()} nodes · {serverResult.graph.directed_edges.toLocaleString()} directed edges</span>
            <span>Closure assumption: OSM way {serverResult.closure.way_id} · {serverResult.closure.physical_segments_removed} physical segment(s) removed · {serverResult.closure.total_removed_edge_length_m.toFixed(1)} m</span>
            <div className="ops-server-directions">
              {(["origin_to_facility", "facility_to_origin"] as const).map((direction) => {
                const summary = serverResult.directions[direction];
                return <div key={direction}>
                  <b>{direction === "origin_to_facility" ? "Origin → facilities" : "Facilities → origin"}</b>
                  <span>{summary.closure_reachable}/{serverResult.facility_count} reachable · {summary.newly_unreachable} newly unreachable · {summary.facilities_with_longer_routes} longer routes</span>
                  <span>Median detour among affected routes: {summary.median_detour_m_affected_routes === null ? "—" : `${summary.median_detour_m_affected_routes.toFixed(1)} m`}</span>
                </div>;
              })}
            </div>
            <span>Origin: OSM node {serverResult.origin.node_id} · snap offset {serverResult.origin.snap_distance_m.toFixed(1)} m · {serverResult.origin.location_basis}</span>
            <span>{serverResult.scenario_assumption}</span>
            <span>Snap method: mapped points or polygon representative points; network distance only, not travel time.</span>
            <div className="ops-server-exports">
              <button className="ops-secondary" type="button" onClick={() => downloadServerResult("json")}>Download full server JSON</button>
              <button className="ops-secondary" type="button" onClick={() => downloadServerResult("csv")}>Download facility impact CSV</button>
              <button className="ops-secondary" type="button" onClick={downloadIncidentDecisionRecord}>Download incident decision record</button>
            </div>
            <details className="ops-server-matrix">
              <summary>Facility route matrix ({serverResult.routes.filter((route) => [route.facility_id, route.facility_name, route.facility_category].some((value) => value.toLocaleLowerCase().includes(serverFacilitySearch.trim().toLocaleLowerCase()))).length} of {serverResult.routes.length})</summary>
              <input type="search" aria-label="Search server facility results" placeholder="Search facility name, category or ID" value={serverFacilitySearch} onChange={(event) => setServerFacilitySearch(event.target.value)} />
              <div className="ops-server-table-wrap"><table><thead><tr><th>Facility</th><th>Category</th><th>Baseline</th><th>After closure</th><th>Detour</th><th>Effect</th><th>Snap</th></tr></thead><tbody>
                {serverResult.routes.filter((route) => [route.facility_id, route.facility_name, route.facility_category].some((value) => value.toLocaleLowerCase().includes(serverFacilitySearch.trim().toLocaleLowerCase()))).map((route) => <tr key={route.facility_id}>
                  <td>{route.facility_name}<small>{route.facility_id}</small></td><td>{route.facility_category}</td>
                  <td>{route.origin_to_facility_baseline_distance_m === null ? "—" : `${Math.round(route.origin_to_facility_baseline_distance_m)} m`}</td>
                  <td>{route.origin_to_facility_closure_status === "unreachable" ? "UNREACHABLE" : route.origin_to_facility_closure_distance_m === null ? "—" : `${Math.round(route.origin_to_facility_closure_distance_m)} m`}</td>
                  <td>{route.origin_to_facility_detour_m === null ? "—" : `${Math.round(route.origin_to_facility_detour_m)} m`}</td>
                  <td>{route.origin_to_facility_effect.replace(/_/g, " ").toUpperCase()}</td>
                  <td>{Math.round(route.facility_snap_distance_m)} m</td>
                </tr>)}
              </tbody></table></div>
            </details>
            <details><summary>Scenario limitations</summary><ul>{serverResult.limitations.map((limitation, index) => <li key={index}>{limitation}</li>)}</ul></details>
          </div>}
          {!serverResult && !serverError && <div className="ops-placeholder" role="status">
            No server scenario has been run in this session. The static map analysis remains available independently; this action requires a reachable backend with committed study inputs.
          </div>}
          <button className="ops-secondary" type="button" onClick={completeRecovery} disabled={!reviewed && !fieldChecked}>
            Reset demonstration workflow
          </button>
        </article>      </div>

      <div className="ops-footer-grid">
        <section className="ops-card ops-log">
          <div className="ops-card-head"><div><span className="ops-step">AUDIT TRAIL</span><h3>Session event log</h3><p className="ops-log-note">Local browser action time · session only, not persistent</p></div>
            <button className="ops-text-button" type="button" onClick={() => { setSamples([]); setReviewed(false); setFieldChecked(false); clearScenarioResult(); setLog(["Prototype session reset · no live device connected"]); }}>Reset session</button>
          </div>
          <ol>{log.map((entry, index) => <li key={`${entry}-${index}`}>{entry}</li>)}</ol>
        </section>
        <section className="ops-card ops-integrity"><span className="ops-step">SAFETY BOUNDARY</span><h3>Unknown is not safe</h3><p>Sensor loss, stale timestamps, invalid readings or a failed gateway must produce an UNKNOWN state and a maintenance escalation. Only an authorised road authority can approve a real closure or reopening.</p></section>
      </div>
    </section>
  );
}
