from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.identity import resolve_member_key
from app.models import CouponRedemption, CouponTemplate, UserCoupon
from app.schemas import (
    CouponApplyQuoteRequest,
    CouponApplyQuoteResponse,
    CouponIssueRequest,
    CouponIssueResponse,
    CouponItem,
    CouponListResponse,
    CouponLockRequest,
    CouponRedeemRequest,
    CouponReleaseRequest,
    CouponStateResponse,
)
from app.reward_service import issue_coupon

router = APIRouter(prefix="/api/v1/coupon", tags=["coupon"])


@router.post("/issue", response_model=CouponIssueResponse)
def issue_user_coupon(payload: CouponIssueRequest, db: Session = Depends(get_db)):
    coupon = issue_coupon(
        db,
        template_code=payload.template_code,
        issued_by=payload.issued_by,
        issued_ref=payload.issued_ref,
        user_id=payload.user_id,
        session_id=payload.session_id,
        prefix=payload.prefix,
    )
    return CouponIssueResponse(status="ISSUED", coupon_code=coupon.coupon_code)


@router.get("/me", response_model=CouponListResponse)
def get_my_coupons(
    status: str | None = Query(default="ISSUED"),
    x_user_id: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    member_key = resolve_member_key(x_user_id, x_session_id)

    query = (
        db.query(UserCoupon, CouponTemplate)
        .join(CouponTemplate, CouponTemplate.id == UserCoupon.coupon_template_id)
        .filter((UserCoupon.user_id == member_key) | (UserCoupon.session_id == x_session_id))
    )
    if status:
        query = query.filter(UserCoupon.status == status)

    rows = query.order_by(UserCoupon.created_at.desc()).limit(100).all()

    return CouponListResponse(
        items=[
            CouponItem(
                coupon_code=uc.coupon_code,
                title=tpl.title,
                discount_type=tpl.discount_type,
                discount_value=float(tpl.discount_value),
                min_order_amount=float(tpl.min_order_amount or 0),
                max_discount_amount=float(tpl.max_discount_amount) if tpl.max_discount_amount is not None else None,
                is_stackable=bool(tpl.is_stackable),
                status=uc.status,
                expires_at=uc.expires_at,
            )
            for uc, tpl in rows
        ]
    )


@router.post("/apply/quote", response_model=CouponApplyQuoteResponse)
def coupon_apply_quote(payload: CouponApplyQuoteRequest, db: Session = Depends(get_db)):
    row = (
        db.query(UserCoupon, CouponTemplate)
        .join(CouponTemplate, CouponTemplate.id == UserCoupon.coupon_template_id)
        .filter(UserCoupon.coupon_code == payload.coupon_code)
        .first()
    )
    if not row:
        return CouponApplyQuoteResponse(valid=False, discount_amount=0, message="Coupon not found")

    user_coupon, tpl = row
    if user_coupon.status not in {"ISSUED", "LOCKED"}:
        return CouponApplyQuoteResponse(valid=False, discount_amount=0, message="Coupon is not available")

    if payload.subtotal < float(tpl.min_order_amount or 0):
        return CouponApplyQuoteResponse(valid=False, discount_amount=0, message="Minimum order amount not met")

    discount_amount = 0.0
    if tpl.discount_type == "PERCENT":
        discount_amount = payload.subtotal * (float(tpl.discount_value) / 100.0)
        if tpl.max_discount_amount is not None:
            discount_amount = min(discount_amount, float(tpl.max_discount_amount))
    elif tpl.discount_type == "FIXED":
        discount_amount = min(float(tpl.discount_value), payload.subtotal)
    elif tpl.discount_type == "FREE_SHIPPING":
        discount_amount = max(payload.shipping_fee, 0)

    return CouponApplyQuoteResponse(
        valid=True,
        discount_amount=round(discount_amount, 2),
        discount_type=tpl.discount_type,
        stackable_with_points=bool(tpl.is_stackable),
        message="Coupon applied successfully",
    )


@router.post("/lock", response_model=CouponStateResponse)
def lock_coupon(payload: CouponLockRequest, db: Session = Depends(get_db)):
    row = db.query(UserCoupon).filter(UserCoupon.coupon_code == payload.coupon_code).first()
    if not row:
        raise HTTPException(status_code=404, detail="Coupon not found")
    if row.status not in {"ISSUED", "LOCKED"}:
        raise HTTPException(status_code=409, detail="Coupon cannot be locked")

    row.status = "LOCKED"
    row.lock_ref = payload.lock_ref
    db.commit()
    return CouponStateResponse(status=row.status, coupon_code=row.coupon_code, lock_ref=row.lock_ref)


@router.post("/redeem", response_model=CouponStateResponse)
def redeem_coupon(payload: CouponRedeemRequest, db: Session = Depends(get_db)):
    row = db.query(UserCoupon).filter(UserCoupon.coupon_code == payload.coupon_code).first()
    if not row:
        raise HTTPException(status_code=404, detail="Coupon not found")
    if row.status not in {"LOCKED", "ISSUED"}:
        raise HTTPException(status_code=409, detail="Coupon cannot be redeemed")

    db.add(
        CouponRedemption(
            user_coupon_id=row.id,
            order_id=payload.order_id,
            discount_amount=payload.discount_amount,
        )
    )
    row.status = "REDEEMED"
    db.commit()
    return CouponStateResponse(status=row.status, coupon_code=row.coupon_code, order_id=payload.order_id)


@router.post("/release", response_model=CouponStateResponse)
def release_coupon(payload: CouponReleaseRequest, db: Session = Depends(get_db)):
    row = db.query(UserCoupon).filter(UserCoupon.coupon_code == payload.coupon_code).first()
    if not row:
        raise HTTPException(status_code=404, detail="Coupon not found")
    if row.status != "LOCKED":
        return CouponStateResponse(status=row.status, coupon_code=row.coupon_code, lock_ref=row.lock_ref)

    if row.lock_ref != payload.lock_ref:
        raise HTTPException(status_code=409, detail="lock_ref mismatch")

    row.status = "ISSUED"
    row.lock_ref = None
    db.commit()
    return CouponStateResponse(status=row.status, coupon_code=row.coupon_code)
