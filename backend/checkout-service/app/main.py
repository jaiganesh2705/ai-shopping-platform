import logging
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.routes.checkout_routes import router as checkout_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [checkout-service] %(message)s")
logger = logging.getLogger("checkout-service")

app = FastAPI(
    title="AI Shopping Platform - Checkout Service",
    description="Builds checkout summaries and places orders from active carts",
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

app.include_router(checkout_router)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = (time.perf_counter() - start) * 1000
    logger.info("%s %s -> %s %.2fms", request.method, request.url.path, response.status_code, duration_ms)
    return response


@app.get("/")
def root():
    return {"service": "checkout-service", "version": "1.0.0", "status": "running"}


@app.get("/api/v1/checkout/health")
def checkout_health():
    return {"message": "checkout API is running", "version": "v1"}