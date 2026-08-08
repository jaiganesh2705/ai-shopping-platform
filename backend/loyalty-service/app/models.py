from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, JSON, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class LoyaltyAccount(Base):
    __tablename__ = "loyalty_accounts"

    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    current_points: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    lifetime_points: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    tier_code: Mapped[str] = mapped_column(String(20), nullable=False, default="SILVER")
    tier_progress_points: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[DateTime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    updated_at: Mapped[DateTime] = mapped_column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())


class LoyaltyLedger(Base):
    __tablename__ = "loyalty_ledger"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("loyalty_accounts.user_id"), nullable=False)
    transaction_type: Mapped[str] = mapped_column(String(30), nullable=False)
    points_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    points_balance_after: Mapped[int] = mapped_column(Integer, nullable=False)
    source_type: Mapped[str] = mapped_column(String(30), nullable=False)
    source_ref: Mapped[str | None] = mapped_column(String(120), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="POSTED")
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    expires_at: Mapped[DateTime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[DateTime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class LoyaltyTierRule(Base):
    __tablename__ = "loyalty_tier_rules"

    tier_code: Mapped[str] = mapped_column(String(20), primary_key=True)
    min_lifetime_points: Mapped[int] = mapped_column(BigInteger, nullable=False)
    earn_multiplier: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    redeem_cap_percent: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    benefits_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[DateTime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class LoyaltyTierHistory(Base):
    __tablename__ = "loyalty_tier_history"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    from_tier: Mapped[str] = mapped_column(String(20), nullable=False)
    to_tier: Mapped[str] = mapped_column(String(20), nullable=False)
    reason: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[DateTime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class CouponTemplate(Base):
    __tablename__ = "coupon_templates"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    template_code: Mapped[str] = mapped_column(String(60), nullable=False, unique=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    discount_type: Mapped[str] = mapped_column(String(20), nullable=False)
    discount_value: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    min_order_amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    max_discount_amount: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    is_stackable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    per_user_limit: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    valid_from: Mapped[DateTime] = mapped_column(DateTime, nullable=False)
    valid_to: Mapped[DateTime] = mapped_column(DateTime, nullable=False)
    eligibility_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[DateTime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    updated_at: Mapped[DateTime] = mapped_column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())


class UserCoupon(Base):
    __tablename__ = "user_coupons"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    session_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    coupon_template_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("coupon_templates.id"), nullable=False)
    coupon_code: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="ISSUED")
    issued_by: Mapped[str] = mapped_column(String(30), nullable=False)
    issued_ref: Mapped[str | None] = mapped_column(String(120), nullable=True)
    lock_ref: Mapped[str | None] = mapped_column(String(120), nullable=True)
    expires_at: Mapped[DateTime | None] = mapped_column(DateTime, nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[DateTime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    updated_at: Mapped[DateTime] = mapped_column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())


class CouponRedemption(Base):
    __tablename__ = "coupon_redemptions"
    __table_args__ = (UniqueConstraint("user_coupon_id", "order_id", name="uq_coupon_redeem_once"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_coupon_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("user_coupons.id"), nullable=False)
    order_id: Mapped[str] = mapped_column(String(80), nullable=False)
    discount_amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    redeemed_at: Mapped[DateTime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class EngagementClaim(Base):
    __tablename__ = "engagement_claims"
    __table_args__ = (UniqueConstraint("claim_type", "campaign_id", "idempotency_key", name="uq_engagement_claim"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    claim_type: Mapped[str] = mapped_column(String(20), nullable=False)
    user_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    session_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    campaign_id: Mapped[str] = mapped_column(String(120), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(120), nullable=False)
    outcome_type: Mapped[str] = mapped_column(String(20), nullable=False)
    outcome_value: Mapped[str | None] = mapped_column(String(120), nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[DateTime] = mapped_column(DateTime, nullable=False, server_default=func.now())
