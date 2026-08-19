from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.identity import resolve_member_key
from app.models import LoyaltyLedger, LoyaltyTierRule
from app.reward_service import get_active_tier_rules, get_or_create_account, post_points
from app.schemas import (
    EarnOrderRequest,
    EarnOrderResponse,
    LinkSessionRequest,
    LinkSessionResponse,
    LoyaltyLedgerItem,
    LoyaltyLedgerResponse,
    LoyaltyMeResponse,
    RedeemCommitRequest,
    RedeemCommitResponse,
    RedeemQuoteRequest,
    RedeemQuoteResponse,
    RedeemReleaseRequest,
    RedeemReleaseResponse,
)
from app.models import EngagementClaim, UserCoupon

router = APIRouter(prefix="/api/v1/loyalty", tags=["loyalty"])

MIN_REDEEM_STEP = 100


@router.get("/me", response_model=LoyaltyMeResponse)
def get_loyalty_me(
    user_id: int | None = Query(default=None),
    x_user_id: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    member_key = user_id if user_id is not None else resolve_member_key(x_user_id, x_session_id)
    account = get_or_create_account(db, member_key)

    rules = get_active_tier_rules(db)
    current_rule = next((r for r in rules if r.tier_code == account.tier_code), None)
    benefits = []
    if current_rule and isinstance(current_rule.benefits_json, dict):
        benefits = list(current_rule.benefits_json.get("benefits", []))

    next_tier = None
    points_to_next_tier = 0
    for rule in rules:
        threshold = int(rule.min_lifetime_points)
        if threshold > int(account.lifetime_points):
            next_tier = rule.tier_code
            points_to_next_tier = threshold - int(account.lifetime_points)
            break

    return LoyaltyMeResponse(
        user_id=member_key,
        current_points=int(account.current_points),
        lifetime_points=int(account.lifetime_points),
        tier=account.tier_code,
        next_tier=next_tier,
        points_to_next_tier=max(points_to_next_tier, 0),
        benefits=benefits,
    )


@router.get("/me/ledger", response_model=LoyaltyLedgerResponse)
def get_loyalty_ledger(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user_id: int | None = Query(default=None),
    x_user_id: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    member_key = user_id if user_id is not None else resolve_member_key(x_user_id, x_session_id)

    total = db.query(func.count(LoyaltyLedger.id)).filter(LoyaltyLedger.user_id == member_key).scalar() or 0
    rows = (
        db.query(LoyaltyLedger)
        .filter(LoyaltyLedger.user_id == member_key)
        .order_by(LoyaltyLedger.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    return LoyaltyLedgerResponse(
        items=[
            LoyaltyLedgerItem(
                id=int(row.id),
                transaction_type=row.transaction_type,
                points_delta=int(row.points_delta),
                source_type=row.source_type,
                source_ref=row.source_ref,
                created_at=row.created_at,
            )
            for row in rows
        ],
        total=int(total),
    )


@router.post("/redeem/quote", response_model=RedeemQuoteResponse)
def redeem_quote(
    payload: RedeemQuoteRequest,
    x_user_id: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    member_key = resolve_member_key(x_user_id, x_session_id)
    account = get_or_create_account(db, member_key)

    tier_rule = db.query(LoyaltyTierRule).filter(LoyaltyTierRule.tier_code == account.tier_code, LoyaltyTierRule.is_active.is_(True)).first()
    cap_percent = float(tier_rule.redeem_cap_percent) if tier_rule else 20.0
    cap_points = int(max(0, payload.subtotal) * (cap_percent / 100.0))
    cap_points = (cap_points // MIN_REDEEM_STEP) * MIN_REDEEM_STEP

    requested = max(0, int(payload.requested_points))
    redeemable = min(requested, int(account.current_points), cap_points)
    redeemable = (redeemable // MIN_REDEEM_STEP) * MIN_REDEEM_STEP

    notes = []
    if requested < MIN_REDEEM_STEP:
        notes.append("min_step_not_met")
    else:
        notes.append("min_step_ok")
    notes.append("tier_cap_ok" if requested <= cap_points else "tier_cap_limited")
    if requested > int(account.current_points):
        notes.append("balance_limited")

    return RedeemQuoteResponse(
        allowed=redeemable > 0,
        redeemable_points=redeemable,
        discount_amount=float(redeemable),
        remaining_points=max(int(account.current_points) - redeemable, 0),
        rule_notes=notes,
    )


@router.post("/redeem/commit", response_model=RedeemCommitResponse)
def redeem_commit(
    payload: RedeemCommitRequest,
    x_user_id: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    member_key = resolve_member_key(x_user_id, x_session_id)
    points_to_redeem = max(0, int(payload.points_to_redeem))
    if points_to_redeem < MIN_REDEEM_STEP:
        points_to_redeem = 0

    try:
        ledger, account = post_points(
            db,
            user_id=member_key,
            points_delta=-points_to_redeem,
            transaction_type="REDEEM",
            source_type="ORDER",
            source_ref=payload.order_id,
            idempotency_key=payload.idempotency_key,
            metadata_json={"cart_id": payload.cart_id},
            enforce_non_negative=True,
        )
    except ValueError:
        return RedeemCommitResponse(
            status="REJECTED",
            points_debited=0,
            current_points=int(get_or_create_account(db, member_key).current_points),
            ledger_txn_id=0,
        )

    return RedeemCommitResponse(
        status="POSTED",
        points_debited=points_to_redeem,
        current_points=int(account.current_points),
        ledger_txn_id=int(ledger.id),
    )


@router.post("/redeem/release", response_model=RedeemReleaseResponse)
def redeem_release(
    payload: RedeemReleaseRequest,
    x_user_id: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    member_key = resolve_member_key(x_user_id, x_session_id)
    points_to_release = max(0, int(payload.points_to_release))

    ledger, account = post_points(
        db,
        user_id=member_key,
        points_delta=points_to_release,
        transaction_type="REVERSAL",
        source_type="ORDER",
        source_ref=payload.order_id,
        idempotency_key=payload.idempotency_key,
        metadata_json={"reason": "checkout_failure_release"},
        enforce_non_negative=True,
    )
    return RedeemReleaseResponse(
        status="POSTED",
        points_released=points_to_release,
        current_points=int(account.current_points),
        ledger_txn_id=int(ledger.id),
    )


@router.post("/earn/order", response_model=EarnOrderResponse)
def earn_order_points(
    payload: EarnOrderRequest,
    x_user_id: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    member_key = resolve_member_key(x_user_id, x_session_id)
    multiplier = max(float(payload.tier_multiplier), 0.0)
    earned = int(max(0, payload.base_points) * multiplier)

    ledger, account = post_points(
        db,
        user_id=member_key,
        points_delta=earned,
        transaction_type="EARN",
        source_type="ORDER",
        source_ref=payload.order_id,
        idempotency_key=payload.idempotency_key,
        metadata_json={"base_points": payload.base_points, "tier_multiplier": multiplier},
        enforce_non_negative=True,
    )
    return EarnOrderResponse(
        status="POSTED",
        points_credited=earned,
        current_points=int(account.current_points),
        tier=account.tier_code,
    )


@router.post("/link-session", response_model=LinkSessionResponse)
def link_session_to_user(
    payload: LinkSessionRequest,
    x_user_id: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    """Migrate a guest session's loyalty data (coupons, points, claims) to a logged-in user.

    Called after successful login/registration to prevent guests from losing their spin
    wheel rewards. Idempotent - can be called multiple times safely.
    """
    if not x_user_id:
        return LinkSessionResponse(status="SKIPPED", user_id=0)

    session_id = (payload.session_id or "").strip()
    if not session_id:
        return LinkSessionResponse(status="SKIPPED", user_id=0)

    user_key = resolve_member_key(x_user_id, None)
    session_key = resolve_member_key(None, session_id)

    if user_key == session_key:
        return LinkSessionResponse(status="NOOP", user_id=user_key)

    # Ensure destination user account exists
    user_account = get_or_create_account(db, user_key)

    # 1. Link guest coupons to the user
    coupons_query = db.query(UserCoupon).filter(
        (UserCoupon.session_id == session_id) | (UserCoupon.user_id == session_key)
    )
    coupons_linked = 0
    for coupon in coupons_query.all():
        coupon.user_id = user_key
        coupons_linked += 1

    # 2. Transfer guest loyalty points to user (from session_key account)
    guest_account = db.query(type(user_account)).filter_by(user_id=session_key).first()
    points_transferred = 0
    ledger_linked = 0
    if guest_account and int(guest_account.current_points) > 0:
        points_transferred = int(guest_account.current_points)
        user_account.current_points = int(user_account.current_points) + points_transferred
        user_account.lifetime_points = int(user_account.lifetime_points) + points_transferred
        guest_account.current_points = 0

    # 3. Re-key ledger entries so history shows on user's account
    ledger_rows = db.query(LoyaltyLedger).filter(LoyaltyLedger.user_id == session_key).all()
    for row in ledger_rows:
        row.user_id = user_key
        ledger_linked += 1

    # 4. Re-key engagement claims (spin history)
    claims_linked = 0
    claim_rows = db.query(EngagementClaim).filter(
        (EngagementClaim.session_id == session_id) | (EngagementClaim.user_id == session_key)
    ).all()
    for claim in claim_rows:
        claim.user_id = user_key
        claims_linked += 1

    db.commit()
    db.refresh(user_account)

    return LinkSessionResponse(
        status="LINKED",
        user_id=user_key,
        coupons_linked=coupons_linked,
        points_transferred=points_transferred,
        ledger_entries_linked=ledger_linked,
        engagement_claims_linked=claims_linked,
    )
