import logging
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.database import Base, SessionLocal, engine
from app.models import LoyaltyTierRule
from app.reward_service import ensure_coupon_template
from app.routes.coupon_routes import router as coupon_router
from app.routes.engagement_routes import router as engagement_router
from app.routes.loyalty_routes import router as loyalty_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [loyalty-service] %(message)s")
logger = logging.getLogger("loyalty-service")

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="AI Shopping Platform - Loyalty Service",
    description="Loyalty points, coupons, and campaign rewards",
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

app.include_router(loyalty_router)
app.include_router(coupon_router)
app.include_router(engagement_router)


def bootstrap_reference_data() -> None:
    db = SessionLocal()
    try:
        if db.query(LoyaltyTierRule).count() == 0:
            db.add_all(
                [
                    LoyaltyTierRule(
                        tier_code="SILVER",
                        min_lifetime_points=0,
                        earn_multiplier=1.00,
                        redeem_cap_percent=20.00,
                        benefits_json={"benefits": ["base_earn"]},
                        is_active=True,
                    ),
                    LoyaltyTierRule(
                        tier_code="GOLD",
                        min_lifetime_points=10000,
                        earn_multiplier=1.20,
                        redeem_cap_percent=30.00,
                        benefits_json={"benefits": ["boosted_earn", "monthly_coupon"]},
                        is_active=True,
                    ),
                    LoyaltyTierRule(
                        tier_code="PLATINUM",
                        min_lifetime_points=30000,
                        earn_multiplier=1.50,
                        redeem_cap_percent=40.00,
                        benefits_json={"benefits": ["max_earn", "priority_campaigns", "shipping_coupon"]},
                        is_active=True,
                    ),
                ]
            )
            db.commit()

        ensure_coupon_template(
            db,
            template_code="SPIN20",
            title="20% off",
            discount_type="PERCENT",
            discount_value=20,
            min_order_amount=3000,
            max_discount_amount=2000,
            is_stackable=False,
        )
        ensure_coupon_template(
            db,
            template_code="SHIPFREE",
            title="Free shipping",
            discount_type="FREE_SHIPPING",
            discount_value=0,
            min_order_amount=0,
            is_stackable=True,
        )
    finally:
        db.close()


bootstrap_reference_data()


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = (time.perf_counter() - start) * 1000
    logger.info("%s %s -> %s %.2fms", request.method, request.url.path, response.status_code, duration_ms)
    return response


@app.get("/")
def root():
    return {"service": "loyalty-service", "version": "1.0.0", "status": "running"}


@app.get("/api/v1/loyalty/health")
def health():
    return {"message": "loyalty API is running", "version": "v1"}
