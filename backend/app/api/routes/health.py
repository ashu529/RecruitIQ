from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.config import Settings, get_settings

router = APIRouter()


class HealthResponse(BaseModel):
    """Public health check payload without environment or secret details."""

    status: str
    app_name: str
    version: str


@router.get("/health", response_model=HealthResponse, summary="Health check")
def health_check(app_settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return basic service health and application identity."""
    return HealthResponse(
        status="ok",
        app_name=app_settings.APP_NAME,
        version=app_settings.APP_VERSION,
    )
