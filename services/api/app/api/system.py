from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings, get_settings
from app.db.engine import get_engine

router = APIRouter(tags=["system"])


class HealthResponse(BaseModel):
    status: str
    service: str


class ReadinessResponse(HealthResponse):
    database: str


class VersionResponse(BaseModel):
    service: str
    version: str


@router.get("/health", operation_id="get_health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", service="api")


@router.get("/ready", operation_id="get_readiness", response_model=ReadinessResponse)
def readiness(engine: Annotated[Engine, Depends(get_engine)]) -> ReadinessResponse:
    try:
        with engine.connect() as connection:
            value = connection.execute(text("SELECT 1")).scalar_one()
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="database unavailable",
        ) from exc
    if value != 1:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="database readiness failed",
        )
    return ReadinessResponse(status="ready", service="api", database="reachable")


@router.get("/version", operation_id="get_version", response_model=VersionResponse)
def version(settings: Annotated[Settings, Depends(get_settings)]) -> VersionResponse:
    return VersionResponse(service="api", version=settings.app_version)
