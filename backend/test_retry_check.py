from osmnx._errors import ResponseStatusCodeError

from app.acquisition.osm import OsmnxFetcher

fetcher = OsmnxFetcher(max_attempts=1)
fetcher._sleep = lambda _: None

try:
    fetcher._call(
        "retry_test",
        lambda: (_ for _ in ()).throw(
            ResponseStatusCodeError("HTTP 429")
        ),
    )
except Exception as exc:
    print(type(exc).__name__)
    print(str(exc))
    print("Attempts:", len(fetcher.attempt_log))