"""Versioned, evidence-bounded network disruption scenarios."""

from __future__ import annotations

BHYLI_BUFFERED_FACILITIES_PATH = (
    "processed/bhayli/essential_facilities/"
    "bhayli_healthcare_facilities_buffer_2km.geojson"
)

SCENARIOS: dict[str, dict] = {
    "savar_n5_2023": {
        "name": "Savar N5 reported-event segment stress test",
        "study_id": "savar",
        "description": (
            "Hypothetical removal of one 111.08 m one-way N5 segment nearest the "
            "6 October 2023 media-reported waterlogging landmark. Origin is the "
            "segment's upstream endpoint; this is not an observed road closure."
        ),
        "roads_path": "processed/transport_network/savar_roads_enriched.geojson",
        "facilities_path": (
            "processed/essential_facilities/savar_healthcare_facilities_enriched.geojson"
        ),
        "origin_node_id": "5619406354",
        "origin_snap_distance_m": 59.88,
        "origin_basis": "reported landmark's nearest endpoint on matched OSM N5 segment",
        "metric_crs": "EPSG:32646",
        "node_coordinate_method": "median",
        "closure": {
            "way_id": "384957857",
            "u": "5619406354",
            "v": "2987573545",
            "segment_length_m": 111.08,
        },
        "limitations": [
            (
                "The media-reported landmark is a location proxy, not event GPS; "
                "it is 57.24 m from the selected road segment."
            ),
            (
                "The one-segment full closure is hypothetical; no source confirms "
                "a full road closure."
            ),
            (
                "The OSM road graph, one-way tags and healthcare feature locations "
                "are not field verified."
            ),
            (
                "Polygon healthcare features use representative points, not "
                "verified public entrances."
            ),
            (
                "Seven facility snaps exceed 50 m and one exceeds 100 m; maximum "
                "snap distance is 102.94 m."
            ),
            (
                "Routes are network distances, not travel times; traffic and "
                "emergency-vehicle rules are not modelled."
            ),
            (
                "The graph is clipped to the project-defined study area and does "
                "not represent roads outside it."
            ),
        ],
    },
    "bhayli_ford": {
        "name": "Bhayli mapped-ford closure stress test",
        "study_id": "bhayli",
        "description": (
            "Hypothetical removal of all directed edges carrying OSM way ID "
            "929704234, tagged as a ford in the mapped road network. The mapped "
            "tag does not prove a flooded or hydraulically significant crossing."
        ),
        "roads_path": "processed/bhayli/transport_network/bhayli_roads_buffer_2km.geojson",
        "facilities_path": BHYLI_BUFFERED_FACILITIES_PATH,
        "origin_path": (
            "processed/bhayli/engineering/ford_service_access_screening_v1/"
            "ford_crossing_point.geojson"
        ),
        "origin_basis": "candidate ford point snapped to nearest road-network node",
        "metric_crs": "EPSG:32643",
        "node_coordinate_method": "mean",
        "closure": {
            "way_id": "929704234",
        },
        "limitations": [
            "The mapped ford tag does not prove a watercourse or hydraulic crossing.",
            "The closure is hypothetical, not evidence of an observed flood closure.",
            (
                "The 2 km buffered OSM driving network has consistent source-node "
                "coordinates but is not field verified."
            ),
            (
                "The mapped healthcare/emergency features include objects outside the "
                "study boundary; completeness and service status are unverified."
            ),
            "Routes are network distances, not travel times.",
            "Nearest-node snapping introduces positional uncertainty.",
            "Roads beyond the 2 km analysis buffer are not represented.",
        ],
    },
}
