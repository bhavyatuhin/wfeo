"""Real HTTP smoke test for the running FastAPI service and committed study data.

Run from backend/: python scripts/smoke_test_api.py --base-url http://127.0.0.1:8765
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def request_json(base_url: str, path: str, *, method: str = "GET") -> dict:
    request = Request(
        f"{base_url.rstrip('/')}{path}",
        method=method,
        headers={"Accept": "application/json"},
    )
    try:
        with urlopen(request, timeout=30) as response:
            if response.status != 200:
                raise RuntimeError(f"{method} {path}: unexpected HTTP {response.status}")
            content_type = response.headers.get("Content-Type", "")
            if "application/json" not in content_type:
                raise RuntimeError(f"{method} {path}: expected JSON, got {content_type!r}")
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"{method} {path}: HTTP {exc.code}: {detail}") from exc
    except (URLError, TimeoutError) as exc:
        raise RuntimeError(f"{method} {path}: request failed: {exc}") from exc
    if not isinstance(payload, dict):
        raise RuntimeError(f"{method} {path}: expected a JSON object")
    return payload


def wait_for_server(base_url: str, attempts: int = 30) -> None:
    last_error: Exception | None = None
    for _ in range(attempts):
        try:
            health = request_json(base_url, "/api/health")
            if health.get("status") != "ok":
                raise RuntimeError(f"health endpoint returned {health!r}")
            return
        except Exception as exc:  # server startup can take several seconds
            last_error = exc
            time.sleep(1)
    raise RuntimeError(f"API did not become healthy: {last_error}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8765")
    args = parser.parse_args()
    base_url = args.base_url.rstrip("/")

    wait_for_server(base_url)
    datasets_payload = request_json(base_url, "/api/datasets")
    datasets = {item["study_id"]: item for item in datasets_payload.get("datasets", [])}
    expected_studies = {"savar", "bhayli"}
    if set(datasets) != expected_studies:
        raise RuntimeError(
            f"expected study datasets {sorted(expected_studies)}, got {sorted(datasets)}"
        )

    required_layers = {
        "savar": {"study-area", "roads", "waterways", "waterbodies"},
        "bhayli": {"study-area", "roads", "intersections", "facilities"},
    }
    for study_id, layer_ids in required_layers.items():
        available = set(datasets[study_id].get("available_layers", []))
        missing = layer_ids - available
        if missing:
            raise RuntimeError(f"{study_id} is missing required layers: {sorted(missing)}")
        for layer_id in sorted(layer_ids):
            layer = request_json(
                base_url, f"/api/datasets/{study_id}/layers/{layer_id}"
            )
            if layer.get("type") != "FeatureCollection" or not isinstance(
                layer.get("features"), list
            ):
                raise RuntimeError(f"{study_id}/{layer_id} is not a GeoJSON FeatureCollection")
            if layer_id in {"study-area", "roads"} and not layer["features"]:
                raise RuntimeError(f"{study_id}/{layer_id} unexpectedly contains no features")

    scenarios_payload = request_json(base_url, "/api/network/scenarios")
    scenarios = {item["scenario_id"]: item for item in scenarios_payload.get("scenarios", [])}
    expected_scenarios = {"savar_n5_2023", "bhayli_ford"}
    if set(scenarios) != expected_scenarios:
        raise RuntimeError(
            f"expected scenarios {sorted(expected_scenarios)}, got {sorted(scenarios)}"
        )
    unavailable = {
        scenario_id: item.get("missing_inputs", [])
        for scenario_id, item in scenarios.items()
        if not item.get("available")
    }
    if unavailable:
        raise RuntimeError(f"network scenarios have missing inputs: {unavailable}")

    print(
        "HTTP smoke test passed: health, both study datasets, required GeoJSON layers, "
        "and both network-scenario input sets are available."
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"HTTP smoke test failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
