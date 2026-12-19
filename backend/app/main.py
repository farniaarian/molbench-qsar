"""FastAPI entrypoint for the MolBench QSAR, Continuous Learning & Boltz-2 Platform."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import get_settings
from app.database import init_db
from app.routers import assay_router, boltz_router, measurements, models_router, predict, targets

settings = get_settings()


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Apply hardened HTTP security headers to all responses."""

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        return response


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Multi-target QSAR machine learning, active data collection, and Boltz-2 benchmark server.",
    lifespan=lifespan,
)

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

app.include_router(targets.router)
app.include_router(assay_router.router)
app.include_router(measurements.router)
app.include_router(predict.router)
app.include_router(models_router.router)
app.include_router(boltz_router.router)


@app.get("/api/health", tags=["System"])
def health_check() -> dict[str, str]:
    return {"status": "ok", "app": settings.app_name, "environment": settings.environment}


# Unified single-container production mode: serve built React SPA if static_dir exists
_static_root = settings.static_dir.resolve()
_index_html = _static_root / "index.html"
if _index_html.is_file():
    _assets_dir = _static_root / "assets"
    if _assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(_assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found.")
        candidate = (_static_root / full_path).resolve()
        # Prevent path traversal outside static_root
        if (
            full_path
            and candidate.is_file()
            and _static_root in candidate.parents
        ):
            return FileResponse(str(candidate))
        return FileResponse(str(_index_html))
