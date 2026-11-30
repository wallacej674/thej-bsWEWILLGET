"""Define the small typed health response used by process and database readiness
endpoints."""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Keep liveness/readiness output minimal rather than exposing connection or
    exception details.
    """

    status: str = "ok"
