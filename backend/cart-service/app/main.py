import logging
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.database import Base, engine
from app.routes.cart_routes import router as cart_router
from app.routes.wishlist_routes import router as wishlist_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [cart-service] %(message)s")
logger = logging.getLogger("cart-service")

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="AI Shopping Platform - Cart Service",
    description="Manages active shopping carts and cart item quantities",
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

app.include_router(cart_router)
app.include_router(wishlist_router)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = (time.perf_counter() - start) * 1000
    logger.info("%s %s -> %s %.2fms", request.method, request.url.path, response.status_code, duration_ms)
    return response


@app.get("/")
def root():
    return {"service": "cart-service", "version": "1.0.0", "status": "running"}


@app.get("/api/v1/cart/health")
def cart_health():
    return {"message": "cart API is running", "version": "v1"}