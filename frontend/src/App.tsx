import { useEffect, useState } from "react";
import { fetchHealth, type Health } from "./api";
import MapView from "./MapView";

type BackendState =
  | { kind: "loading" }
  | { kind: "ok"; health: Health }
  | { kind: "error"; message: string };

export default function App() {
  const [backend, setBackend] = useState<BackendState>({ kind: "loading" });

  useEffect(() => {
    const controller = new AbortController();
    fetchHealth(controller.signal)
      .then((health) => setBackend({ kind: "ok", health }))
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        const message = error instanceof Error ? error.message : "Unknown error";
        setBackend({ kind: "error", message });
      });
    return () => controller.abort();
  }, []);

  return (
    <div className="layout">
      <aside className="panel">
        <h1>Urban flood transport resilience</h1>

        <section aria-labelledby="backend-heading">
          <h2 id="backend-heading">Backend</h2>
          {backend.kind === "loading" && <p role="status">Connecting to the API…</p>}
          {backend.kind === "ok" && (
            <p role="status" className="ok">
              Connected: {backend.health.service} v{backend.health.version}
            </p>
          )}
          {backend.kind === "error" && (
            <p role="alert" className="error">
              Cannot reach the API ({backend.message}). Start it with <code>make backend</code>.
            </p>
          )}
        </section>

        <section aria-labelledby="area-heading">
          <h2 id="area-heading">Study area</h2>
          <p>Not selected yet. Candidate areas of 5–15 km² in Savar will be proposed for review.</p>
        </section>

        <section aria-labelledby="layers-heading">
          <h2 id="layers-heading">Layers</h2>
          <p>
            No data loaded. Observed flooding, environmental susceptibility and simulated
            disruption will appear as separate, labelled layers.
          </p>
        </section>
      </aside>
      <main className="map-region">
        <MapView />
      </main>
    </div>
  );
}
