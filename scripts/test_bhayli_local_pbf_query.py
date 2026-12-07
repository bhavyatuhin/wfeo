from pathlib import Path
from pyrosm import OSM
import inspect

pbf = Path("data/raw/osm_extracts/western-zone-latest.osm.pbf")
if not pbf.exists():
    raise FileNotFoundError(pbf)

# Covers all 15 P1 candidates with a margin around the outermost points.
bbox = [73.105, 22.283, 73.137, 22.304]

print("Pyrosm version/API:")
import pyrosm
print(getattr(pyrosm, "__version__", "version unavailable"))
print(inspect.signature(OSM.get_data_by_custom_criteria))

print("\nOpening local PBF with a Bhayli bounding box...")
osm = OSM(str(pbf), bounding_box=bbox)

filters = {
    "waterway": ["river", "stream", "canal", "drain", "ditch"],
    "natural": ["water"],
    "man_made": ["drain"],
    "landuse": ["basin"],
    "water": ["pond", "lake", "reservoir"],
    "bridge": ["yes"],
    "culvert": ["yes"],
    "ford": ["yes"]
}

print("Extracting mapped drainage and water features...")
gdf = osm.get_data_by_custom_criteria(
    custom_filter=filters,
    filter_type="keep"
)

if gdf is None:
    print("Pyrosm returned None.")
else:
    print(f"\nFeatures returned: {len(gdf)}")
    print("Geometry types:")
    print(gdf.geom_type.value_counts(dropna=False).to_string())
    print("\nAvailable columns:")
    print(", ".join(map(str, gdf.columns)))
    tag_columns = [
        c for c in [
            "id", "osm_type", "name", "waterway", "natural",
            "water", "man_made", "landuse", "bridge",
            "culvert", "ford", "geometry"
        ] if c in gdf.columns
    ]
    if tag_columns:
        print("\nFeature sample:")
        print(gdf[tag_columns].head(15).drop(columns=["geometry"], errors="ignore").to_string(index=False))
