import logging
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.database import Base
from app.routes.categories_routes import router as categories_router
from app.routes.products_routes import router as products_router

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
