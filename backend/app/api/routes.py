from datetime import UTC, datetime

from fastapi import APIRouter
from pydantic import BaseModel

from app.core.evidence import EVIDENCE_CLASS_DEFINITIONS
from app.core.geometry import METRIC_CRS, TARGET_AREA_KM2, check_study_area

router = APIRouter(prefix="/api")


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
        metric_crs=METRIC_CRS,
        errors=r.errors,
        warnings=r.warnings,
    )
