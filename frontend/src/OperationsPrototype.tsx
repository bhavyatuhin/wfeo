import { useMemo, useState } from "react";

type AlertState = "unknown" | "normal" | "watch" | "warning";

type Props = {
  studyName: string;
  isBhayli: boolean;
};

const BHAYLI_STRESS_TEST = {
  name: "Mapped-ford closure stress test",
  tested: 88,
  reachable: 87,
  unreachable: 0,
  longer: 87,
  minDetourM: 105,
  maxDetourM: 275,
  detourLabel: "shortest-route distance increase",
  sourceUrl: "https://github.com/bhavyatuhin/wfeo/blob/main/data/processed/bhayli/engineering/ford_network_accessibility_v2/analysis_summary.json",
  note: "Precomputed 2 km buffered OSM driving-network result · 88 mapped healthcare/emergency features · one origin-to-facility route was already unreachable in baseline · hypothetical mapped-ford closure only · not observed flood evidence or emergency travel-time validation.",
};

const SAVAR_STRESS_TEST = {
  name: "N5 reported-event segment stress test",
  tested: 95,
  reachable: 95,
  unreachable: 0,
  longer: 30,
  minDetourM: 322.77,
  maxDetourM: 322.77,
  detourLabel: "median detour among affected routes",
  sourceUrl: "https://github.com/bhavyatuhin/wfeo/blob/main/data/processed/savar/network_resilience/n5_event_accessibility_v2/analysis_summary.json",
  note: "Precomputed directed OSM graph result · one hypothetical 111.08 m N5 segment removed · event landmark is 57.24 m from the selected segment. Reverse direction: 93/95 facilities reach the event endpoint in baseline; two are already unreachable. Facility snap median 18.99 m, maximum 102.94 m; polygon facilities use representative points, not verified entrances. Not an observed road closure.",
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

export default function OperationsPrototype({ studyName, isBhayli }: Props) {
  const [reading, setReading] = useState(18);
  const [watchThreshold, setWatchThreshold] = useState(30);
  const [warningThreshold, setWarningThreshold] = useState(45);
  const [samples, setSamples] = useState<number[]>([]);
  const [sensorAvailable, setSensorAvailable] = useState(true);
  const [reviewed, setReviewed] = useState(false);
  const [fieldChecked, setFieldChecked] = useState(false);
  const [closureRun, setClosureRun] = useState(false);
  const [log, setLog] = useState<string[]>([
    "Prototype session opened · no live device connected",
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

  function addLog(message: string) {
    const actionTime = new Date().toLocaleTimeString();
    setLog((current) => [`${actionTime} · ${message}`, ...current].slice(0, 8));
  }

  function addSample() {
    if (!sensorAvailable || !thresholdsValid) return;
    setSamples((current) => [...current, reading].slice(-20));
    setReviewed(false);
    setFieldChecked(false);
    setClosureRun(false);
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

  function runClosureScenario() {
    setClosureRun(true);
    addLog(
      isBhayli
        ? "Precomputed hypothetical Bhayli mapped-ford result revealed"
        : "Precomputed hypothetical Savar N5 segment result revealed",
    );
  }

  function completeRecovery() {
    setClosureRun(false);
    setFieldChecked(false);
    setReviewed(false);
    addLog("Reopening workflow completed in prototype · no real road status changed");
  }

  function toggleSensor() {
    if (!sensorAvailable) setSamples([]);
    setSensorAvailable((available) => !available);
    setReviewed(false);
    setFieldChecked(false);
    setClosureRun(false);
    addLog(sensorAvailable ? "Sensor feed interrupted · status becomes UNKNOWN" : "Synthetic sensor feed restored");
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
            <div>
              <span className="ops-step">01 / MONITOR</span>
              <h3>Water-level node</h3>
            </div>
            <span className="ops-tag">SIMULATED</span>
          </div>
          <div className="ops-reading">
            <strong>{lastReading === null ? "—" : lastReading.toFixed(0)}</strong>
            <span>cm</span>
          </div>
          <p className="ops-muted">
            {lastReading === null
              ? "No sample recorded in this session."
              : "Latest synthetic reading · relative level only"}
          </p>
          <label className="ops-field">
            <span>Test reading <b>{reading} cm</b></span>
            <input
              aria-label="Synthetic water level reading"
              type="range"
              min="0"
              max="100"
              step="1"
              value={reading}
              onChange={(event) => setReading(Number(event.target.value))}
            />
          </label>
          <button className="ops-primary" type="button" onClick={addSample} disabled={!sensorAvailable || !thresholdsValid}>
            Add synthetic sample
          </button>
          <button className="ops-secondary" type="button" onClick={toggleSensor}>
            {sensorAvailable ? "Simulate sensor outage" : "Restore demo feed"}
          </button>
          <div className="ops-sample-meta">
            <span>Samples in rolling window</span>
            <strong>{samples.slice(-5).length} / 5</strong>
          </div>
        </article>

        <article className="ops-card">
          <div className="ops-card-head">
            <div>
              <span className="ops-step">02 / INTERPRET</span>
              <h3>Alert configuration</h3>
            </div>
            <span className="ops-tag ops-tag-warn">NOT CALIBRATED</span>
          </div>
          <p className="ops-muted">
            Illustrative thresholds for software testing only. A surveyed road datum and authority-approved safe-passage criteria are required before deployment.
          </p>
          <div className="ops-thresholds">
            <label className="ops-field">
              <span>Watch threshold (cm)</span>
              <input type="number" min="0" max="99" value={watchThreshold} onChange={(event) => { setWatchThreshold(Number(event.target.value)); setReviewed(false); setFieldChecked(false); setClosureRun(false); }} />
            </label>
            <label className="ops-field">
              <span>Warning threshold (cm)</span>
              <input type="number" min="1" max="100" value={warningThreshold} onChange={(event) => { setWarningThreshold(Number(event.target.value)); setReviewed(false); setFieldChecked(false); setClosureRun(false); }} />
            </label>
          </div>
          {!thresholdsValid && <p className="ops-error" role="alert">Warning threshold must be greater than the watch threshold. Alert state is UNKNOWN.</p>}
          <div className="ops-rule">
            <strong>Minimum 3 valid samples · 3 of the last 5</strong>
            <span>are required to classify Watch or Warning. Fewer samples or stale data means UNKNOWN, never safe.</span>
          </div>
          <div className="ops-sample-strip" aria-label="Recent synthetic samples">
            {samples.slice(-5).map((sample, index) => (
              <span key={`${samples.length - 5 + index}-${sample}`} data-level={sample >= warningThreshold ? "warning" : sample >= watchThreshold ? "watch" : "normal"}>
                {sample}
              </span>
            ))}
            {samples.length === 0 && <span className="ops-empty-sample">Awaiting test samples</span>}
          </div>
        </article>

        <article className="ops-card ops-action">
          <div className="ops-card-head">
            <div>
              <span className="ops-step">03 / VERIFY</span>
              <h3>Human review</h3>
            </div>
            <span className="ops-tag">AUTHORITY CONTROL</span>
          </div>
          <p className="ops-muted">
            Sensor thresholds create an advisory, not a road closure. A designated person must review the signal and verify conditions on site.
          </p>
          <div className="ops-checklist">
            <div data-done={reviewed}><i>{reviewed ? "✓" : "1"}</i><span>Operator reviews alert and data quality</span></div>
            <div data-done={fieldChecked}><i>{fieldChecked ? "✓" : "2"}</i><span>Field-check step is recorded</span></div>
            <div data-done={closureRun}><i>{closureRun ? "✓" : "3"}</i><span>Access impact scenario is run</span></div>
          </div>
          <button className="ops-primary" type="button" onClick={acknowledge} disabled={alertState === "normal" || alertState === "unknown" || reviewed}>
            Acknowledge advisory
          </button>
          <button className="ops-secondary" type="button" onClick={completeFieldCheck} disabled={!reviewed || fieldChecked}>
            Record demo field check
          </button>
        </article>

        <article className="ops-card ops-network">
          <div className="ops-card-head">
            <div>
              <span className="ops-step">04 / PRESERVE ACCESS</span>
              <h3>Road-network response</h3>
            </div>
            <span className="ops-tag">SCENARIO MODEL</span>
          </div>
          {(() => {
            const scenario = isBhayli ? BHAYLI_STRESS_TEST : SAVAR_STRESS_TEST;
            return (
              <>
                <p className="ops-muted">
                  {isBhayli
                    ? "Reveal the precomputed Bhayli mapped-ford stress test. It is a hypothetical scenario and is not inferred from the synthetic water reading."
                    : "Reveal the precomputed Savar N5 event-location stress test. It removes one mapped road segment near the reported 2023 waterlogging landmark; it is not an observed closure."}
                  {" "}The browser prototype does not recalculate the road graph.
                </p>
                <button className="ops-primary" type="button" onClick={runClosureScenario} disabled={!fieldChecked || closureRun}>
                  Show precomputed {isBhayli ? "mapped-ford" : "N5 segment"} result
                </button>
                {closureRun ? (
                  <div className="ops-results" aria-live="polite">
                    <div><strong>{scenario.reachable} / {scenario.tested}</strong><span>destinations remain reachable in the tested graph</span></div>
                    <div><strong>{scenario.unreachable}</strong><span>destinations become newly unreachable in this scenario</span></div>
                    <div><strong>{scenario.longer} / {scenario.tested}</strong><span>routes become longer after the hypothetical closure</span></div>
                    <div><strong>+{scenario.minDetourM === scenario.maxDetourM ? scenario.minDetourM.toFixed(2) : `${scenario.minDetourM}–${scenario.maxDetourM}`} m</strong><span>{scenario.detourLabel}</span></div>
                    <p>{scenario.note} No live sensor data or dynamic browser-side recalculation is involved.</p>
                    {isBhayli && (
                      <>
                        <div><strong>72,843 / 73,124</strong><span>modelled residents have a route to a mapped healthcare feature; 280 fall in two disconnected OSM road components with no mapped healthcare node (about 214 m and 1.11 km from the facility-connected component), a mapping gap rather than proof of no real-world access</span></div>
                        <div><strong>83 / 73,124</strong><span>modelled residents have a longer nearest-healthcare network distance under this hypothetical closure</span></div>
                        <a className="ops-source-link" href="https://github.com/bhavyatuhin/wfeo/blob/main/data/processed/bhayli/engineering/population_weighted_access_v1/population_access_metrics.json" target="_blank" rel="noreferrer">Open WorldPop population-weighted analysis ↗</a>
                      </>
                    )}
                    <a className="ops-source-link" href={scenario.sourceUrl} target="_blank" rel="noreferrer">Open source route analysis summary ↗</a>
                  </div>
                ) : (
                  <div className="ops-placeholder">Complete the review and demo field-check steps to unlock this precomputed route-impact demonstration.</div>
                )}
                <button className="ops-secondary" type="button" onClick={completeRecovery} disabled={!closureRun}>
                  Complete reopening drill
                </button>
              </>
            );
          })()}
        </article>
      </div>

      <div className="ops-footer-grid">
        <section className="ops-card ops-log">
          <div className="ops-card-head">
            <div>
              <span className="ops-step">AUDIT TRAIL</span>
              <h3>Session event log</h3>
              <p className="ops-log-note">Local browser action time · synthetic session</p>
            </div>
            <button className="ops-text-button" type="button" onClick={() => { setSamples([]); setReviewed(false); setFieldChecked(false); setClosureRun(false); setLog(["Prototype session reset · no live device connected"]); }}>
              Reset session
            </button>
          </div>
          <ol>
            {log.map((entry, index) => <li key={`${entry}-${index}`}>{entry}</li>)}
          </ol>
        </section>
        <section className="ops-card ops-integrity">
          <span className="ops-step">SAFETY BOUNDARY</span>
          <h3>Unknown is not safe</h3>
          <p>Sensor loss, stale timestamps, invalid readings or a failed gateway must produce an UNKNOWN state and a maintenance escalation. Only an authorised road authority can approve a real closure or reopening.</p>
        </section>
      </div>
    </section>
  );
}
