"""Expose process liveness and database readiness outside the versioned API. Database
failures are mapped to the standard application error envelope."""

from fastapi import APIRouter
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.errors import AppError
from app.db.session import get_engine
from app.schemas.health import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Report process liveness without requiring account authentication."""
    return HealthResponse()


@router.get("/health/db", response_model=HealthResponse)
def database_health() -> HealthResponse:
    """Probe database reachability while hiding connection/driver details from the
    response.
    """
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as error:
        raise AppError(
            503,
            "database_unavailable",
            "Database health check failed.",
        ) from error
    return HealthResponse()
