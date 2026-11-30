"""Attach browser security and cache-control headers to API responses. Frontend static-
host headers are configured separately in frontend/vercel.json."""

from fastapi import Request, Response
from starlette.middleware.base import RequestResponseEndpoint


async def add_security_headers(
    request: Request, call_next: RequestResponseEndpoint
) -> Response:
    """Attach API browser policies and disable caching for every non-health response."""
    response = await call_next(request)
    response.headers["Strict-Transport-Security"] = (
        "max-age=63072000; includeSubDomains"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if response.headers.get("content-type", "").startswith("application/json"):
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; frame-ancestors 'none'"
        )
    if request.url.path not in {"/health", "/health/db"}:
        response.headers["Cache-Control"] = "no-store"
    return response
