from pathlib import Path
import geopandas as gpd
from pyrosm import OSM
from pyproj import Transformer
from shapely.ops import transform

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

STUDIES = [
    ("Savar", "savar_study_area.geojson",
     "bangladesh-latest.osm.pbf", "EPSG:32646"),
    ("Bhayli", "bhayli_study_area.geojson",
     "western-zone-latest.osm.pbf", "EPSG:32643"),
]

for name, boundary_file, pbf_file, metric_crs in STUDIES:
    print(f"\n{'=' * 55}\n{name.upper()} — EXACT BOUNDARY AUDIT\n{'=' * 55}")

    boundary = gpd.read_file(DATA / "boundaries" / boundary_file).to_crs("EPSG:4326")
    polygon = boundary.geometry.union_all()

    forward = Transformer.from_crs(
        "EPSG:4326", metric_crs, always_xy=True
    ).transform
    backward = Transformer.from_crs(
        metric_crs, "EPSG:4326", always_xy=True
    ).transform

    study_metric = transform(forward, polygon)
    buffered = transform(backward, study_metric.buffer(500))
    bbox = list(buffered.bounds)

    osm = OSM(
        str(DATA / "raw" / "osm_extracts" / pbf_file),
        bounding_box=bbox,
        keep_node_info=True,
    )

    nodes, edges = osm.get_network(
        network_type="driving",
        nodes=True,
        extra_attributes=["surface", "bridge", "tunnel", "layer"],
    )

    # Exact road intersection and length inside the study polygon
    edges_metric = edges.to_crs(metric_crs)
    clipped_edges = gpd.clip(edges_metric, study_metric)
    clipped_edges = clipped_edges[
        clipped_edges.geometry.notna() &
        ~clipped_edges.geometry.is_empty
    ].copy()

    print("\nROAD NETWORK")
    print("Nodes inside boundary:",
          int(nodes.geometry.within(polygon).sum()))
    print("Road segments intersecting boundary:", len(clipped_edges))
    print("Road length inside boundary (km):",
          round(clipped_edges.geometry.length.sum() / 1000, 3))

    if "highway" in clipped_edges.columns:
        print("\nRoad classes:")
        print(clipped_edges["highway"].explode().value_counts().head(15).to_string())

    if "surface" in clipped_edges.columns:
        print("\nRoad surfaces:")
        print(clipped_edges["surface"].explode().value_counts().head(12).to_string())

    # Facilities intersecting the exact study boundary
    facilities = osm.get_data_by_custom_criteria(
        osm_keys_to_keep=["amenity", "healthcare", "emergency"],
        keep_nodes=True,
        keep_ways=True,
        keep_relations=True,
        keep_other_tags=False,
    )

    facilities = facilities[
        facilities.geometry.notna() &
        ~facilities.geometry.is_empty
    ].copy()

    inside = facilities[
        facilities.geometry.intersects(polygon)
    ].copy()

    print("\nFACILITIES")
    print("Raw buffered features:", len(facilities))
    print("Features intersecting study boundary:", len(inside))

    for key in ["amenity", "healthcare", "emergency"]:
        if key in inside.columns:
            print(f"\n{key.upper()} categories:")
            print(inside[key].dropna().value_counts().to_string())

    print("\nAUDIT COMPLETE")
