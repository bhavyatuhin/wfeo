from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.evidence import EVIDENCE_CLASS_DEFINITIONS
from app.core.geometry import TARGET_AREA_KM2, check_study_area
from app.network.disruption import list_scenarios, run_scenario
from app.datasets.catalog import (
    DEFAULT_DATA_DIR,
    DatasetCatalogError,
    LayerMalformedError,
    discover_datasets,
    get_dataset_layer,
    get_dataset_summary,
)

router = APIRouter(prefix="/api")


def get_data_dir() -> Path:
    configured = get_settings().data_dir
    return Path(configured) if configured else DEFAULT_DATA_DIR


class Health(BaseModel):
    status: str
    service: str
    version: str
    time_utc: datetime


@router.get("/health", response_model=Health)
def health() -> Health:
    return Health(
        status="ok",
        service="transport-resilience-backend",
        version="0.0.1",
        time_utc=datetime.now(UTC),
    )


@router.get("/evidence-classes")
def evidence_classes() -> dict[str, str]:
    """The vocabulary that keeps observed, susceptible and simulated layers distinct."""
    return {k.value: v for k, v in EVIDENCE_CLASS_DEFINITIONS.items()}


class StudyAreaRequest(BaseModel):
    geometry: dict  # GeoJSON Polygon geometry, coordinates as [lon, lat]


class StudyAreaResponse(BaseModel):
    is_valid: bool
    area_km2: float | None
    within_target_range: bool
    target_range_km2: tuple[float, float]
    metric_crs: str
    errors: list[str]
    warnings: list[str]


@router.post("/study-area/validate", response_model=StudyAreaResponse)
def validate_study_area(req: StudyAreaRequest) -> StudyAreaResponse:
    r = check_study_area(req.geometry)
    return StudyAreaResponse(
        is_valid=r.is_valid,
        area_km2=r.area_km2,
        within_target_range=r.within_target_range,
        target_range_km2=TARGET_AREA_KM2,
        metric_crs=r.metric_crs,
        errors=r.errors,
        warnings=r.warnings,
    )


@router.get("/datasets")
def list_datasets(data_dir: Path = Depends(get_data_dir)) -> dict[str, Any]:  # noqa: B008
    return discover_datasets(data_dir=data_dir)


@router.get("/datasets/{study_id}/summary")
def dataset_summary(
    study_id: str,
    run_id: str | None = Query(default=None),
    data_dir: Path = Depends(get_data_dir),  # noqa: B008
) -> dict[str, Any]:
    try:
        return get_dataset_summary(study_id, data_dir=data_dir, run_id=run_id)
    except DatasetCatalogError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/datasets/{study_id}/layers/{layer_id}")
def dataset_layer(
    study_id: str,
    layer_id: str,
    run_id: str | None = Query(default=None),
    data_dir: Path = Depends(get_data_dir),  # noqa: B008
) -> dict[str, Any]:
    try:
        return get_dataset_layer(study_id, layer_id, data_dir=data_dir, run_id=run_id)
    except LayerMalformedError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except DatasetCatalogError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/network/scenarios")
def network_scenarios(data_dir: Path = Depends(get_data_dir)) -> dict[str, Any]:  # noqa: B008
    """List versioned, evidence-bounded network closure scenarios and input availability."""
    return list_scenarios(data_dir)


@router.post("/network/scenarios/{scenario_id}/run")
def run_network_scenario(
    scenario_id: str,
    data_dir: Path = Depends(get_data_dir),  # noqa: B008
) -> dict[str, Any]:
    """Rebuild the directed road graph and recompute baseline/closure routes."""
    try:
        return run_scenario(scenario_id, data_dir=data_dir)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Unknown network scenario.") from exc
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=503,
            detail="Required network scenario input is not available in this deployment.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
