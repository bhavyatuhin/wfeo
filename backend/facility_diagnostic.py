
from pathlib import Path

from shapely.geometry import shape

from app.acquisition.osm import (
    DEFAULT_CATEGORIES,
    OsmnxFetcher,
    overpass_tag_filter,
)
from app.core.config import get_settings
from tests.phase1_test_fixtures import square_geojson

settings = get_settings()

fetcher = OsmnxFetcher(
    overpass_url=settings.overpass_url,
    contact=settings.osm_contact,
    cache_folder=Path(".cache/osm-diagnostic"),
    timeout_s=30,
    max_attempts=1,
    retry_delay_s=0,
)

tags = overpass_tag_filter(DEFAULT_CATEGORIES)

print("QUERY TAGS:", tags)

polygon = shape(square_geojson(1000))
features = fetcher.fetch_features(polygon, tags)

print("FACILITIES RETURNED:", len(features))
print("COLUMNS:", list(features.columns))
print(features.head())
