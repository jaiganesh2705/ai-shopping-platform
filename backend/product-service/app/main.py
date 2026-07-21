import logging
import os
import time
from pathlib import Path
from urllib.parse import unquote

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

from app.database import Base
from app.routes.categories_routes import router as categories_router
from app.routes.products_routes import router as products_router
from app.routes.search_routes import router as search_router
from app.routes.analytics_routes import router as analytics_router
from app.routes.ads_routes import router as ads_router
from app.routes.ai_usage_routes import router as ai_usage_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [product-service] %(message)s",
)
logger = logging.getLogger("product-service")

# NOTE: Schema is managed by Alembic migrations (k8s Job).
# Do NOT call Base.metadata.create_all() here — it forces a DB connection
# at import time and will crash the service when Cloud SQL requires proxy.

app = FastAPI(
    title="AI Shopping Platform - Product Service",
    description="Provides catalog, categories, and product APIs",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(categories_router)
app.include_router(products_router)
app.include_router(search_router)
app.include_router(analytics_router)
app.include_router(ads_router)
app.include_router(ai_usage_router)

# Serve local image folder when LOCAL_IMAGE_PATH is set (local dev only).
# This explicit route is more robust on Windows paths with spaces and '&'.
_local_image_path = os.getenv("LOCAL_IMAGE_PATH", "")
_local_image_root = Path(_local_image_path).resolve() if _local_image_path else None
if _local_image_root and _local_image_root.is_dir():
    logger.info("Local image server enabled at /images from %s", _local_image_root)


@app.get("/images/{image_path:path}")
def serve_local_image(image_path: str):
    if not _local_image_root or not _local_image_root.is_dir():
        raise HTTPException(status_code=404, detail="Local image storage not configured")

    decoded_path = unquote(image_path)
    candidate = (_local_image_root / decoded_path).resolve()

    # Protect against path traversal outside LOCAL_IMAGE_PATH.
    if _local_image_root not in candidate.parents and candidate != _local_image_root:
        raise HTTPException(status_code=400, detail="Invalid image path")

    if not candidate.is_file():
        raise HTTPException(status_code=404, detail="Image not found")

    return FileResponse(str(candidate))


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = (time.perf_counter() - start) * 1000
    logger.info(
        "%s %s -> %s %.2fms",
        request.method,
        request.url.path,
        response.status_code,
        duration_ms,
    )
    return response


@app.get("/")
def root():
    return {"service": "product-service", "version": "1.0.0", "status": "running"}


@app.get("/api/v1/categories/health")
def categories_health():
    return {"message": "product categories API is running", "version": "v1"}
