
from pathlib import Path
import importlib.util

ROOT = Path(__file__).resolve().parent.parent

ORIGINAL_SCRIPT = (
    ROOT / "scripts" / "build_bhayli_engineering_catchments.py"
)

MOSAIC_DEM = (
    ROOT / "data" / "processed" / "bhayli" / "engineering"
    / "dem_mosaic_15km_v1" / "bhayli_dem_mosaic_30m_utm.tif"
)

OUTPUT_DIR = (
    ROOT / "data" / "processed" / "bhayli" / "engineering"
    / "drainage_catchment_15km_mosaic_v1"
)


def main():

    print("=" * 72)
    print("B H A Y L I   C A T C H M E N T   M O D E L")
    print("SOURCE: VERIFIED 15 KM DEM MOSAIC")
    print("=" * 72)

    for path in [ORIGINAL_SCRIPT, MOSAIC_DEM]:
        if not path.exists():
            raise FileNotFoundError(f"Missing required file: {path}")

    if OUTPUT_DIR.exists():
        raise FileExistsError(
            "Output directory already exists. Nothing overwritten:\n"
            f"{OUTPUT_DIR}"
        )

    import rasterio

    with rasterio.open(MOSAIC_DEM) as dem:
        if str(dem.crs) != "EPSG:32643":
            raise ValueError(f"Unexpected DEM CRS: {dem.crs}")

        if abs(dem.res[0] - 30) > 0.001 or abs(dem.res[1] - 30) > 0.001:
            raise ValueError(f"Unexpected DEM resolution: {dem.res}")

        if dem.nodata is None:
            raise ValueError("Mosaic has no declared NoData value.")

        if dem.dataset_mask().min() == 0:
            raise ValueError(
                "Mosaic contains invalid cells. Recheck coverage first."
            )

        print("DEM:", MOSAIC_DEM)
        print("CRS:", dem.crs)
        print("Resolution:", dem.res)
        print("Dimensions:", dem.width, "x", dem.height)
        print("Bounds:", dem.bounds)

    spec = importlib.util.spec_from_file_location(
        "bhayli_original_catchment_model",
        ORIGINAL_SCRIPT,
    )

    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load original catchment script.")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    # Redirect only the input DEM and output folder.
    # All original modelling methods and settings are retained.
    module.SOURCE_DEM = MOSAIC_DEM
    module.OUTPUT_DIR = OUTPUT_DIR

    print("\nOriginal model settings retained:")
    print("Buffer:", module.BUFFER_M, "m")
    print("Cell size:", module.CELL_SIZE, "m")
    print("Flow method: D8")
    print("Depression conditioning: fill to pour point")
    print("Outlets: edge")
    print("Stream thresholds:", module.STREAM_THRESHOLDS_HA)

    print("\nNew output directory:", OUTPUT_DIR)
    print("\nStarting original model...\n")

    module.main()

    print("\nModel execution returned successfully.")
    print("Original script was not modified.")
    print("Original DEM tiles were not modified.")


if __name__ == "__main__":
    main()
