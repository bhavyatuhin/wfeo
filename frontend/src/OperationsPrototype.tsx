import { useEffect, useMemo, useState } from "react";
import {
  fetchNetworkScenarios,
  runNetworkScenario,
  type NetworkScenarioAvailability,
  type NetworkScenarioResult,
} from "./api";

type AlertState = "unknown" | "normal" | "watch" | "warning";

type Props = {
  studyName: string;
  isBhayli: boolean;
  apiBase?: string;
  onScenarioResult?: (result: NetworkScenarioResult | null) => void;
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

export default function OperationsPrototype({ studyName, isBhayli, apiBase = "", onScenarioResult }: Props) {
  const [reading, setReading] = useState(18);
  const [watchThreshold, setWatchThreshold] = useState(30);
  const [warningThreshold, setWarningThreshold] = useState(45);
  const [samples, setSamples] = useState<number[]>([]);
  const [sensorAvailable, setSensorAvailable] = useState(true);
  const [reviewed, setReviewed] = useState(false);
  const [fieldChecked, setFieldChecked] = useState(false);
  const [scenarioList, setScenarioList] = useState<NetworkScenarioAvailability[]>([]);
  const [scenarioResult, setScenarioResult] = useState<NetworkScenarioResult | null>(null);
  const [scenarioLoading, setScenarioLoading] = useState(false);
  const [scenarioError, setScenarioError] = useState<string | null>(null);
  const [scenarioListLoading, setScenarioListLoading] = useState(true);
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
      !sensorAvailable || !thresholdsValid
        ? "unknown"
        : classify(samples, watchThreshold, warningThreshold),
    [samples, sensorAvailable, thresholdsValid, watchThreshold, warningThreshold],
  );
  const lastReading = samples.length ? samples[samples.length - 1] : null;
  const studyId = isBhayli ? "bhayli" : "savar";
  const selectedScenario = scenarioList.find((scenario) => scenario.study_id === studyId) ?? null;

  useEffect(() => {
    const controller = new AbortController();
    setScenarioListLoading(true);
    setScenarioError(null);
    fetchNetworkScenarios(apiBase, controller.signal)
      .then((response) => setScenarioList(response.scenarios))
      .catch((error: unknown) => {
        if (error instanceof Error && error.name === "AbortError") return;
        setScenarioError(error instanceof Error ? error.message : "Could not load network scenarios.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setScenarioListLoading(false);
      });
    return () => controller.abort();
  }, [apiBase]);

  useEffect(() => {
    clearScenarioResult();
    setScenarioError(null);
  }, [studyId]);

  function clearScenarioResult() {
    setScenarioResult(null);
    onScenarioResult?.(null);
  }

  function addLog(message: string) {
    const actionTime = new Date().toLocaleTimeString();
    setLog((current) => [`${actionTime} · ${message}`, ...current].slice(0, 8));
  }

  function addSample() {
    if (!sensorAvailable || !thresholdsValid) return;
    setSamples((current) => [...current, reading].slice(-20));
    setReviewed(false);
    setFieldChecked(false);
    clearScenarioResult();
    addLog(`Synthetic water-level sample recorded · ${reading} cm`);
  }

  function acknowledge() {
    setReviewed(true);
    addLog("Operator acknowledged advisory · demonstration only");
  }

  function completeFieldCheck() {
    setFieldChecked(true);
    addLog("Field-check step completed in prototype · not a real inspection");
  }

  async function runClosureScenario() {
    if (!selectedScenario?.available || scenarioLoading) return;
    setScenarioLoading(true);
    setScenarioError(null);
    clearScenarioResult();
    try {
      const result = await runNetworkScenario(selectedScenario.scenario_id, apiBase);
      setScenarioResult(result);
      onScenarioResult?.(result);
      addLog(`Backend recomputed ${result.scenario_name} · ${result.facility_count} mapped facilities`);
    } catch (error) {
      const message = error instanceof Error ? error.message : "Scenario recomputation failed.";
      setScenarioError(message);
      addLog(`Network scenario failed · ${message}`);
    } finally {
      setScenarioLoading(false);
    }
  }

  function completeRecovery() {
    clearScenarioResult();
    setFieldChecked(false);
    setReviewed(false);
    addLog("Reopening drill completed in prototype · no real road status changed");
  }

  function toggleSensor() {
    if (!sensorAvailable) setSamples([]);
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
  const direction = scenarioResult?.directions.origin_to_facility;
  const affectedRoutes = scenarioResult?.routes
    .filter((route) => route.origin_to_facility_effect === "longer")
    .sort((a, b) => (b.origin_to_facility_detour_m ?? 0) - (a.origin_to_facility_detour_m ?? 0))
    .slice(0, 5) ?? [];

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
          <p className="ops-muted">{lastReading === null ? "No sample recorded in this session." : "Latest synthetic reading · relative level only"}</p>
          <label className="ops-field">
            <span>Test reading <b>{reading} cm</b></span>
            <input aria-label="Synthetic water level reading" type="range" min="0" max="100" step="1" value={reading} onChange={(event) => setReading(Number(event.target.value))} />
          </label>
          <button className="ops-primary" type="button" onClick={addSample} disabled={!sensorAvailable || !thresholdsValid}>Add synthetic sample</button>
          <button className="ops-secondary" type="button" onClick={toggleSensor}>{sensorAvailable ? "Simulate feed outage" : "Restore demo feed"}</button>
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
            <div data-done={Boolean(scenarioResult)}><i>{scenarioResult ? "✓" : "3"}</i><span>Backend access-impact scenario is recomputed</span></div>
          </div>
          <button className="ops-primary" type="button" onClick={acknowledge} disabled={alertState === "normal" || alertState === "unknown" || reviewed}>Acknowledge advisory</button>
          <button className="ops-secondary" type="button" onClick={completeFieldCheck} disabled={!reviewed || fieldChecked}>Record demo field check</button>
        </article>

        <article className="ops-card ops-network">
          <div className="ops-card-head">
            <div><span className="ops-step">04 / PRESERVE ACCESS</span><h3>Road-network response</h3></div>
            <span className="ops-tag">LIVE API RECOMPUTATION</span>
          </div>
          <p className="ops-muted">The selected study area's versioned hypothetical closure is sent to the FastAPI service. The backend rebuilds the directed road graph and recomputes baseline and closure routes; results are not inferred from the synthetic reading.</p>
          {scenarioListLoading && <div className="ops-placeholder" role="status">Checking backend scenario availability…</div>}
          {!scenarioListLoading && !scenarioError && selectedScenario && (
            <div className="ops-scenario-meta">
              <strong>{selectedScenario.name}</strong>
              <span>{selectedScenario.available ? "Required research inputs available" : "Scenario inputs unavailable in this deployment"}</span>
              <p>{selectedScenario.description}</p>
              {selectedScenario.missing_inputs.length > 0 && <p>Missing inputs: {selectedScenario.missing_inputs.join(", ")}</p>}
            </div>
          )}
          {!scenarioListLoading && !selectedScenario && !scenarioError && <div className="ops-placeholder">No configured scenario is listed for this study area.</div>}
          {scenarioError && <p className="ops-error" role="alert">{scenarioError}</p>}
          <button className="ops-primary" type="button" onClick={runClosureScenario} disabled={!fieldChecked || !selectedScenario?.available || scenarioLoading}>
            {scenarioLoading ? "Recomputing road network…" : `Run ${isBhayli ? "Bhayli mapped-ford" : "Savar N5"} scenario`}
          </button>
          {scenarioResult && direction && (
            <div className="ops-results" aria-live="polite">
              <div><strong>{direction.closure_reachable} / {direction.baseline_reachable}</strong><span>destinations remain reachable in the tested origin-to-facility graph</span></div>
              <div><strong>{direction.newly_unreachable}</strong><span>destinations become newly unreachable after the hypothetical closure</span></div>
              <div><strong>{direction.facilities_with_longer_routes} / {scenarioResult.facility_count}</strong><span>routes become longer after recomputation</span></div>
              <div><strong>{direction.median_detour_m_affected_routes === null ? "—" : `+${direction.median_detour_m_affected_routes.toFixed(1)} m`}</strong><span>median detour among affected routes</span></div>
              <div><strong>{direction.maximum_detour_m === null ? "—" : `+${direction.maximum_detour_m.toFixed(1)} m`}</strong><span>maximum detour among routes with a longer path</span></div>
              <p>Recomputed {new Date(scenarioResult.generated_utc).toLocaleString()} · {scenarioResult.graph.nodes.toLocaleString()} nodes · {scenarioResult.graph.directed_edges.toLocaleString()} directed edges before closure · {scenarioResult.closure.physical_segments_removed} physical segment(s) removed.</p>
              <div className="ops-scenario-meta"><strong>Largest route increases in this direction</strong>
                {affectedRoutes.length ? <ol>{affectedRoutes.map((route) => <li key={route.facility_id}>{route.facility_name} · +{route.origin_to_facility_detour_m?.toFixed(1)} m ({route.origin_to_facility_detour_percent?.toFixed(1)}%)</li>)}</ol> : <p>No longer routes were identified.</p>}
              </div>
              <p className="ops-map-legend">Map overlay: dashed grey = baseline route · solid green = alternative route · dashed orange = hypothetical closed link. The overlay is drawn on the study-area map.</p>
              <p>{scenarioResult.scenario_assumption}</p>
              <ul>{scenarioResult.limitations.map((limitation) => <li key={limitation}>{limitation}</li>)}</ul>
            </div>
          )}
          <button className="ops-secondary" type="button" onClick={completeRecovery} disabled={!scenarioResult}>Complete reopening drill</button>
        </article>
      </div>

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
