from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.database import SessionLocal
from app.models import CouponTemplate, UserCoupon
from app.reward_service import ensure_coupon_template, get_or_create_account, issue_coupon, post_points


def _ensure_templates():
    db = SessionLocal()
    try:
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
        ensure_coupon_template(
            db,
            template_code="WELCOME10",
            title="Welcome 10% off",
            discount_type="PERCENT",
            discount_value=10,
            min_order_amount=2000,
            max_discount_amount=1000,
            is_stackable=False,
        )
    finally:
        db.close()


def _seed_member(user_id: int, session_id: str):
    db = SessionLocal()
    try:
        account = get_or_create_account(db, user_id)

        post_points(
            db,
            user_id=user_id,
            points_delta=300,
            transaction_type="BONUS",
            source_type="MANUAL",
            source_ref="seed-welcome",
            idempotency_key=f"seed:{user_id}:welcome",
            metadata_json={"note": "welcome bonus"},
        )
        post_points(
            db,
            user_id=user_id,
            points_delta=180,
            transaction_type="EARN",
            source_type="ORDER",
            source_ref="ORD-SEED-001",
            idempotency_key=f"seed:{user_id}:order-001",
            metadata_json={"order_total": 18000},
        )
        post_points(
            db,
            user_id=user_id,
            points_delta=200,
            transaction_type="BONUS",
            source_type="SCRATCH",
            source_ref="cart-scratch-seed",
            idempotency_key=f"seed:{user_id}:scratch-001",
            metadata_json={"campaign_id": "cart-scratch-2026-08"},
        )

        template = db.query(CouponTemplate).filter(CouponTemplate.template_code == "SPIN20").first()
        has_coupon = (
            db.query(UserCoupon)
            .filter(UserCoupon.user_id == user_id, UserCoupon.coupon_template_id == template.id)
            .first()
            if template
            else None
        )
        if not has_coupon:
            coupon = issue_coupon(
                db,
                template_code="SPIN20",
                issued_by="SEED",
                issued_ref="seed-script",
                user_id=user_id,
                session_id=session_id,
                prefix="SPIN20",
            )
            coupon.expires_at = datetime.now(timezone.utc) + timedelta(days=7)
            db.commit()

        account = get_or_create_account(db, user_id)
        print(f"Seeded user {user_id} with current_points={account.current_points}, tier={account.tier_code}")
    finally:
        db.close()


def main():
    _ensure_templates()
    _seed_member(user_id=1024, session_id="web-seed-1024")
    _seed_member(user_id=2048, session_id="web-seed-2048")
    print("Loyalty seed completed.")


if __name__ == "__main__":
    main()
