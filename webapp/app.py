"""FastAPI application for the OpenJyotish mobile web edition."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.requests import Request

from jhora import __version__ as JHORA_VERSION
from webapp import service
from webapp.schemas import ChartRequest, OptionsResponse, PlacesResponse

logger = logging.getLogger("webapp")

STATIC_DIR = Path(__file__).resolve().parent / "static"

CSP = (
    "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
    "connect-src 'self'; font-src 'self'; base-uri 'none'; form-action 'self'; "
    "frame-ancestors 'none'"
)

app = FastAPI(
    title="OpenJyotish Web",
    description=(
        "Mobile browser edition of the OpenJyotish Vedic astrology toolkit. "
        "All calculations reuse the existing jhora engines and Swiss Ephemeris."
    ),
    version=JHORA_VERSION,
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)


@app.middleware("http")
async def _headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("X-Frame-Options", "DENY")
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    # Swagger UI at /api/docs loads its assets from a CDN, so CSP is only
    # applied to the application surface (never weakens the app itself).
    if request.url.path not in ("/api/docs", "/api/openapi.json"):
        response.headers.setdefault("Content-Security-Policy", CSP)
    return response


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "openjyotish-web",
        "version": JHORA_VERSION,
        "ephemeris_files": service.ephemeris_files_installed(),
    }


@app.get("/api/options", response_model=OptionsResponse)
def options() -> dict:
    return service.get_options()


@app.get("/api/places", response_model=PlacesResponse)
def places(
    q: str = Query(..., min_length=2, max_length=60, description="City name prefix"),
    limit: int = Query(8, ge=1, le=20),
) -> dict:
    return {"results": service.search_places(q, limit)}


@app.get("/api/chart", include_in_schema=False)
def chart_method_not_allowed() -> JSONResponse:
    return JSONResponse(
        {"detail": "Method Not Allowed"},
        status_code=405,
        headers={"Allow": "POST"},
    )


@app.post("/api/chart")
def chart(payload: ChartRequest) -> JSONResponse:
    try:
        result = service.build_chart(payload.dict())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except HTTPException:
        raise
    except Exception:
        logger.exception("chart calculation failed")
        raise HTTPException(status_code=500, detail="Chart calculation failed") from None
    return JSONResponse(result)


# Static frontend is mounted last so it never shadows /api routes.
app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")
