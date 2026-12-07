"""OPT-IN tests that contact the real public OSM services (Overpass, Nominatim).

Excluded by default.  Run with:   uv run pytest -m network -s
Needs internet access; be considerate of the public servers (these tests make 2-3 small requests).
Results are written to a temporary directory, never to data/.
"""

import json

import pytest

from app.acquisition.osm import OsmnxFetcher, acquire_osm
from app.acquisition.screening import CandidateSpec, resolve_boundary
from app.core.config import get_settings
from tests.phase1_test_fixtures import square_geojson

pytestmark = pytest.mark.network


from tests.phase1_test_fixtures import square_geojson

pytestmark = pytest.mark.network


@pytest.fixture
def fetcher(tmp_path):
    s = get_settings()
    return OsmnxFetcher(
        overpass_url=s.overpass_url,
        contact=s.osm_contact,
        cache_folder=tmp_path / "cache",
        timeout_s=30,
        max_attempts=1,
        retry_delay_s=0,
    )


def test_real_overpass_acquisition_small_area(tmp_path, fetcher):
    # A 1 km square near Savar: a GEOMETRIC test area, not a study-area candidate.
    r = acquire_osm(
        square_geojson(1000),
        candidate_id="integration_check",
        buffer_m=0,
        output_root=tmp_path / "raw",
        manifest_dir=tmp_path / "man",
        fetcher=fetcher,
    )
    m = json.loads(r.manifest_path.read_text(encoding="utf-8"))
    assert m["data_origin"] == "real_observation" and m["synthetic_warning"] is None
    assert m["source"]["attribution"].endswith("OpenStreetMap contributors")
    assert r.summary["nodes"] > 0 and r.summary["total_road_length_km"] > 0
    assert m["retrieval"]["service"]["overpass_url"].startswith("http")
    print(
        "\nreal acquisition summary:",
        {
            k: r.summary[k]
            for k in (
                "nodes",
                "road_segments",
                "total_road_length_km",
                "intersections",
                "connected_components",
                "facilities_total",
            )
        },
    )

def test_real_boundary_geocoding_savar_municipality(fetcher):
    try:
        geom, info = resolve_boundary(
            CandidateSpec(
                "savar_municipality",
                "Savar",
                {
                    "type": "nominatim",
                    "query": "Savar Municipality, Dhaka, Bangladesh",
                },
            ),
            fetcher,
        )
    except AcquisitionError as exc:
        if "did not geocode query" in str(exc) and "Polygon" in str(exc):
            pytest.skip(
                "Nominatim returned no polygon geometry for Savar Municipality."
            )
        raise

    assert geom["type"] in {"Polygon", "MultiPolygon"}
    print("\nboundary info:", info)