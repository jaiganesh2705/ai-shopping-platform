from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models import CouponTemplate, LoyaltyAccount, LoyaltyLedger, LoyaltyTierRule, UserCoupon


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def get_or_create_account(db: Session, user_id: int) -> LoyaltyAccount:
    account = db.query(LoyaltyAccount).filter(LoyaltyAccount.user_id == user_id).first()
    if account:
        return account

    account = LoyaltyAccount(
        user_id=user_id,
        current_points=0,
        lifetime_points=0,
        tier_code="SILVER",
        tier_progress_points=0,
    )
    db.add(account)
    db.commit()
    db.refresh(account)
    return account


def get_active_tier_rules(db: Session) -> list[LoyaltyTierRule]:
    return (
        db.query(LoyaltyTierRule)
        .filter(LoyaltyTierRule.is_active.is_(True))
        .order_by(LoyaltyTierRule.min_lifetime_points.asc())
        .all()
    )


def update_account_tier(db: Session, account: LoyaltyAccount) -> None:
    rules = get_active_tier_rules(db)
    if not rules:
        return

    target = rules[0]
    for rule in rules:
        if account.lifetime_points >= int(rule.min_lifetime_points):
            target = rule
        else:
            break

    account.tier_code = target.tier_code


def post_points(
    db: Session,
    *,
    user_id: int,
    points_delta: int,
    transaction_type: str,
    source_type: str,
    source_ref: str | None,
    idempotency_key: str,
    metadata_json: dict | None = None,
    enforce_non_negative: bool = True,
) -> tuple[LoyaltyLedger, LoyaltyAccount]:
    existing = db.query(LoyaltyLedger).filter(LoyaltyLedger.idempotency_key == idempotency_key).first()
    if existing:
        account = get_or_create_account(db, user_id)
        return existing, account

    account = get_or_create_account(db, user_id)
    next_points = account.current_points + points_delta
    if enforce_non_negative and next_points < 0:
        raise ValueError("insufficient_points")
    account.current_points = max(next_points, 0)
    if points_delta > 0:
        account.lifetime_points = int(account.lifetime_points) + points_delta
    update_account_tier(db, account)

    ledger = LoyaltyLedger(
        user_id=user_id,
        transaction_type=transaction_type,
        points_delta=points_delta,
        points_balance_after=account.current_points,
        source_type=source_type,
        source_ref=source_ref,
        idempotency_key=idempotency_key,
        status="POSTED",
        metadata_json=metadata_json,
    )
    db.add(ledger)
    db.commit()
    db.refresh(ledger)
    db.refresh(account)
    return ledger, account


def ensure_coupon_template(
    db: Session,
    *,
    template_code: str,
    title: str,
    discount_type: str,
    discount_value: float,
    min_order_amount: float = 0,
    max_discount_amount: float | None = None,
    is_stackable: bool = False,
) -> CouponTemplate:
    row = db.query(CouponTemplate).filter(CouponTemplate.template_code == template_code).first()
    if row:
        return row

    now = utcnow()
    row = CouponTemplate(
        template_code=template_code,
        title=title,
        discount_type=discount_type,
        discount_value=Decimal(str(discount_value)),
        min_order_amount=Decimal(str(min_order_amount)),
        max_discount_amount=Decimal(str(max_discount_amount)) if max_discount_amount is not None else None,
        is_stackable=is_stackable,
        per_user_limit=1,
        valid_from=now - timedelta(days=1),
        valid_to=now + timedelta(days=365),
        eligibility_json={"segments": ["all"]},
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def issue_coupon(
    db: Session,
    *,
    template_code: str,
    issued_by: str,
    issued_ref: str | None,
    user_id: int | None = None,
    session_id: str | None = None,
    prefix: str = "COUPON",
) -> UserCoupon:
    template = db.query(CouponTemplate).filter(CouponTemplate.template_code == template_code).first()
    if not template:
        raise ValueError(f"Unknown coupon template: {template_code}")

    suffix = uuid4().hex[:6].upper()
    code = f"{prefix}-{suffix}"
    row = UserCoupon(
        user_id=user_id,
        session_id=session_id,
        coupon_template_id=template.id,
        coupon_code=code,
        status="ISSUED",
        issued_by=issued_by,
        issued_ref=issued_ref,
        expires_at=template.valid_to,
        metadata_json={"template_code": template_code},
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row
