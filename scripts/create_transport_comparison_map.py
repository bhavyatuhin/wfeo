
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import geopandas as gpd


ROOT = Path(__file__).resolve().parent.parent
PROCESSED = ROOT / "data" / "processed"
BOUNDARIES = ROOT / "data" / "boundaries"
OUTPUT_DIR = ROOT / "reports" / "figures"

STUDIES = {
    "savar": {
        "title": "SAVAR, BANGLADESH",
        "crs": "EPSG:32646",
    },
    "bhayli": {
        "title": "BHAYLI, VADODARA, INDIA",
        "crs": "EPSG:32643",
    },
}


def read_layer(path, target_crs, allow_empty=False):
    if not path.exists():
        raise FileNotFoundError(f"Missing map input: {path}")

    frame = gpd.read_file(path)

    frame = frame[
        frame.geometry.notna()
        & ~frame.geometry.is_empty
    ].copy()

    if frame.empty:
        if not allow_empty:
            raise ValueError(f"Empty map layer: {path}")

        # Empty GeoJSON FeatureCollections may have no CRS metadata.
        if frame.crs is None:
            frame = frame.set_crs(target_crs)
        else:
            frame = frame.to_crs(target_crs)

        return frame

    if frame.crs is None:
        raise ValueError(f"Missing CRS: {path}")

    return frame.to_crs(target_crs)


def study_paths(study):
    base = PROCESSED / study
    evidence = base / "hydrology_robustness" / "transport_evidence"

    if study == "savar":
        roads_path = PROCESSED / "transport_network" / "savar_roads.geojson"
        healthcare_path = (
            PROCESSED / "essential_facilities"
            / "savar_healthcare_facilities.geojson"
        )
    else:
        roads_path = (
            base / "transport_network" / "bhayli_roads.geojson"
        )
        healthcare_path = (
            base / "essential_facilities"
            / "bhayli_healthcare_facilities.geojson"
        )

    return {
        "boundary": BOUNDARIES / f"{study}_study_area.geojson",
        "roads": roads_path,
        "waterways": base / "hydrology" / "waterways.geojson",
        "healthcare": healthcare_path,
        "stable_corridor": (
            base / "hydrology_robustness" / "stable_10ha.geojson"
        ),
        "sensitive_corridor": (
            base / "hydrology_robustness" / "sensitive_10ha.geojson"
        ),
        "stable_roads": evidence / "roads_stable_10ha.geojson",
        "sensitive_roads": evidence / "roads_sensitive_10ha.geojson",
    }


def add_scale_bar(ax, length_m=1000):
    xmin, xmax = ax.get_xlim()
    ymin, ymax = ax.get_ylim()

    x = xmin + (xmax - xmin) * 0.06
    y = ymin + (ymax - ymin) * 0.055
    bar_length = min(length_m, (xmax - xmin) * 0.22)

    ax.plot(
        [x, x + bar_length],
        [y, y],
        color="#222222",
        linewidth=3,
        solid_capstyle="butt",
        zorder=20,
    )

    ax.text(
        x + bar_length / 2,
        y + (ymax - ymin) * 0.018,
        f"{bar_length / 1000:g} km",
        ha="center",
        va="bottom",
        fontsize=8,
        color="#222222",
        zorder=20,
    )


def add_north_arrow(ax):
    ax.annotate(
        "N",
        xy=(0.94, 0.91),
        xytext=(0.94, 0.83),
        xycoords="axes fraction",
        textcoords="axes fraction",
        ha="center",
        va="center",
        fontsize=10,
        fontweight="bold",
        arrowprops={
            "arrowstyle": "-|>",
            "color": "#222222",
            "lw": 1.4,
        },
        zorder=20,
    )


def plot_study(ax, study):
    config = STUDIES[study]
    paths = study_paths(study)
    crs = config["crs"]

    boundary = read_layer(paths["boundary"], crs)
    roads = read_layer(paths["roads"], crs)
    waterways = read_layer(
        paths["waterways"], crs, allow_empty=True
    )
    healthcare = read_layer(paths["healthcare"], crs)

    stable_corridor = read_layer(
        paths["stable_corridor"], crs, allow_empty=True
    )
    sensitive_corridor = read_layer(
        paths["sensitive_corridor"], crs, allow_empty=True
    )

    stable_roads = read_layer(
        paths["stable_roads"], crs, allow_empty=True
    )
    sensitive_roads = read_layer(
        paths["sensitive_roads"], crs, allow_empty=True
    )

    # Study boundary
    boundary.boundary.plot(
        ax=ax,
        color="#202020",
        linewidth=1.5,
        zorder=10,
    )

    # Terrain-derived corridor areas
    if not sensitive_corridor.empty:
        sensitive_corridor.plot(
            ax=ax,
            color="#E7A04B",
            alpha=0.42,
            edgecolor="#B66A1C",
            linewidth=0.35,
            zorder=1,
        )

    if not stable_corridor.empty:
        stable_corridor.plot(
            ax=ax,
            color="#527B9B",
            alpha=0.72,
            edgecolor="#244C6B",
            linewidth=0.45,
            zorder=2,
        )

    # Full mapped road network
    roads.plot(
        ax=ax,
        color="#B7B7B7",
        linewidth=0.38,
        alpha=0.72,
        zorder=3,
    )

    # Road segments geometrically inside sensitive corridors
    if not sensitive_roads.empty:
        sensitive_roads.plot(
            ax=ax,
            color="#C56B16",
            linewidth=1.15,
            alpha=0.95,
            zorder=5,
        )

    # Road segments geometrically inside stable corridors
    if not stable_roads.empty:
        stable_roads.plot(
            ax=ax,
            color="#174E78",
            linewidth=1.7,
            alpha=1.0,
            zorder=6,
        )

    # Mapped waterways
    if not waterways.empty:
        waterways.plot(
            ax=ax,
            color="#168AAD",
            linewidth=1.5,
            zorder=7,
        )

    # Healthcare: representative points allow polygon facilities
    # and point facilities to share one clear symbol.
    health_points = healthcare.copy()
    health_points.geometry = health_points.geometry.representative_point()

    health_points.plot(
        ax=ax,
        color="#A32638",
        markersize=15,
        marker="o",
        edgecolor="white",
        linewidth=0.45,
        zorder=8,
    )

    # Set extent from the study boundary with a small margin.
    minx, miny, maxx, maxy = boundary.total_bounds
    pad_x = (maxx - minx) * 0.055
    pad_y = (maxy - miny) * 0.055

    ax.set_xlim(minx - pad_x, maxx + pad_x)
    ax.set_ylim(miny - pad_y, maxy + pad_y)

    ax.set_aspect("equal")
    ax.set_title(
        config["title"],
        fontsize=13,
        fontweight="bold",
        loc="left",
        pad=12,
    )

    ax.set_xlabel("UTM easting (m)", fontsize=8)
    ax.set_ylabel("UTM northing (m)", fontsize=8)
    ax.tick_params(labelsize=7)
    ax.grid(
        True,
        linewidth=0.35,
        alpha=0.35,
        linestyle=":",
    )

    add_scale_bar(ax)
    add_north_arrow(ax)

    return {
        "roads": len(roads),
        "healthcare": len(healthcare),
        "waterways": len(waterways),
        "stable_road_features": len(stable_roads),
        "sensitive_road_features": len(sensitive_roads),
        "stable_road_km": (
            stable_roads.geometry.length.sum() / 1000
            if not stable_roads.empty else 0
        ),
        "sensitive_road_km": (
            sensitive_roads.geometry.length.sum() / 1000
            if not sensitive_roads.empty else 0
        ),
    }


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Refuse to overwrite previous figures.
    base_name = "transport_corridor_comparison"
    output_png = OUTPUT_DIR / f"{base_name}.png"
    output_pdf = OUTPUT_DIR / f"{base_name}.pdf"

    version = 1
    while output_png.exists() or output_pdf.exists():
        version += 1
        output_png = OUTPUT_DIR / f"{base_name}_v{version}.png"
        output_pdf = OUTPUT_DIR / f"{base_name}_v{version}.pdf"

    fig, axes = plt.subplots(
        1,
        2,
        figsize=(16, 9),
        constrained_layout=False,
    )

    summaries = {}

    for ax, study in zip(axes, STUDIES):
        summaries[study] = plot_study(ax, study)

    legend_items = [
        Patch(
            facecolor="#E7A04B",
            edgecolor="#B66A1C",
            alpha=0.65,
            label="Sensitive terrain-derived corridor",
        ),
        Patch(
            facecolor="#527B9B",
            edgecolor="#244C6B",
            label="Stable terrain-derived corridor",
        ),
        Line2D(
            [0], [0],
            color="#B7B7B7",
            linewidth=1.5,
            label="Mapped road network",
        ),
        Line2D(
            [0], [0],
            color="#C56B16",
            linewidth=2,
            label="Road segments inside sensitive corridors",
        ),
        Line2D(
            [0], [0],
            color="#174E78",
            linewidth=2.5,
            label="Road segments inside stable corridors",
        ),
        Line2D(
            [0], [0],
            color="#168AAD",
            linewidth=2,
            label="Mapped waterways",
        ),
        Line2D(
            [0], [0],
            marker="o",
            color="w",
            markerfacecolor="#A32638",
            markeredgecolor="white",
            markersize=8,
            label="Healthcare facilities",
        ),
        Line2D(
            [0], [0],
            color="#202020",
            linewidth=1.5,
            label="Study-area boundary",
        ),
    ]

    fig.legend(
        handles=legend_items,
        loc="lower center",
        ncol=4,
        frameon=False,
        fontsize=9,
        bbox_to_anchor=(0.5, 0.075),
    )

    fig.suptitle(
        "TRANSPORT NETWORKS & TERRAIN-DERIVED CORRIDORS",
        fontsize=17,
        fontweight="bold",
        y=0.97,
    )

    fig.text(
        0.5,
        0.925,
        "Comparative spatial screening | 10 ha contributing-area threshold",
        ha="center",
        fontsize=10,
        color="#555555",
    )

    fig.text(
        0.5,
        0.025,
        "Screening evidence only: corridor intersections do not establish "
        "observed flooding, road closure, or loss of healthcare access. "
        "Mapped waterways are incomplete.",
        ha="center",
        fontsize=8,
        color="#555555",
        wrap=True,
    )

    plt.subplots_adjust(
        left=0.055,
        right=0.98,
        top=0.87,
        bottom=0.22,
        wspace=0.13,
    )

    fig.savefig(
        output_png,
        dpi=300,
        bbox_inches="tight",
        facecolor="white",
    )

    fig.savefig(
        output_pdf,
        bbox_inches="tight",
        facecolor="white",
    )

    plt.close(fig)

    print("\nMAP CREATED SUCCESSFULLY")
    print("PNG:", output_png)
    print("PDF:", output_pdf)

    print("\nMAP LAYER COUNTS")
    for study, values in summaries.items():
        print(f"\n{study.upper()}")
        for key, value in values.items():
            print(f"  {key}: {value}")


if __name__ == "__main__":
    main()
