from datetime import datetime

from pydantic import BaseModel, Field


class LoyaltyMeResponse(BaseModel):
    user_id: int
    current_points: int
    lifetime_points: int
    tier: str
    next_tier: str | None = None
    points_to_next_tier: int = 0
    benefits: list[str] = Field(default_factory=list)


class LoyaltyLedgerItem(BaseModel):
    id: int
    transaction_type: str
    points_delta: int
    source_type: str
    source_ref: str | None = None
    created_at: datetime


class LoyaltyLedgerResponse(BaseModel):
    items: list[LoyaltyLedgerItem]
    total: int


class RedeemQuoteRequest(BaseModel):
    cart_id: int
    requested_points: int
    currency: str = "JPY"
    subtotal: float


class RedeemQuoteResponse(BaseModel):
    allowed: bool
    redeemable_points: int
    discount_amount: float
    remaining_points: int
    rule_notes: list[str] = Field(default_factory=list)


class RedeemCommitRequest(BaseModel):
    order_id: str
    cart_id: int
    points_to_redeem: int
    idempotency_key: str


class RedeemCommitResponse(BaseModel):
    status: str
    points_debited: int
    current_points: int
    ledger_txn_id: int


class RedeemReleaseRequest(BaseModel):
    order_id: str
    points_to_release: int
    idempotency_key: str


class RedeemReleaseResponse(BaseModel):
    status: str
    points_released: int
    current_points: int
    ledger_txn_id: int


class EarnOrderRequest(BaseModel):
    order_id: str
    base_points: int
    tier_multiplier: float = 1.0
    idempotency_key: str


class EarnOrderResponse(BaseModel):
    status: str
    points_credited: int
    current_points: int
    tier: str


class LinkSessionRequest(BaseModel):
    session_id: str


class LinkSessionResponse(BaseModel):
    status: str
    user_id: int
    coupons_linked: int = 0
    points_transferred: int = 0
    ledger_entries_linked: int = 0
    engagement_claims_linked: int = 0


class CouponItem(BaseModel):
    coupon_code: str
    title: str
    discount_type: str
    discount_value: float
    min_order_amount: float
    max_discount_amount: float | None = None
    is_stackable: bool = False
    status: str
    expires_at: datetime | None = None


class CouponListResponse(BaseModel):
    items: list[CouponItem]


class CouponApplyQuoteRequest(BaseModel):
    coupon_code: str
    cart_id: int
    subtotal: float
    shipping_fee: float = 0


class CouponApplyQuoteResponse(BaseModel):
    valid: bool
    discount_amount: float
    discount_type: str | None = None
    stackable_with_points: bool = False
    message: str


class CouponLockRequest(BaseModel):
    coupon_code: str
    lock_ref: str
    idempotency_key: str


class CouponRedeemRequest(BaseModel):
    coupon_code: str
    order_id: str
    discount_amount: float
    idempotency_key: str


class CouponReleaseRequest(BaseModel):
    coupon_code: str
    lock_ref: str


class CouponStateResponse(BaseModel):
    status: str
    coupon_code: str
    lock_ref: str | None = None
    order_id: str | None = None


class CouponIssueRequest(BaseModel):
    template_code: str
    issued_by: str
    issued_ref: str | None = None
    user_id: int | None = None
    session_id: str | None = None
    prefix: str = "COUPON"


class CouponIssueResponse(BaseModel):
    status: str
    coupon_code: str


class RewardClaimRequest(BaseModel):
    campaign_id: str
    user_id: int | None = None
    session_id: str | None = None
    idempotency_key: str


class RewardClaimResponse(BaseModel):
    status: str
    outcome_type: str
    coupon_code: str | None = None
    points: int | None = None
    message: str
