from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.cart_client import clear_cart_after_order, get_cart_from_cart_service
from app.database import get_db
from app.loyalty_client import (
    commit_redeem_points,
    earn_order_points,
    get_loyalty_profile,
    lock_coupon,
    quote_coupon,
    quote_redeem_points,
    redeem_coupon,
    release_coupon,
    release_redeemed_points,
)
from app.models import Order, OrderItem
from app.schemas import CheckoutQuoteRequest, CheckoutQuoteResponse, CheckoutResponse, OrderHistoryItem, OrderHistoryResponse, PlaceOrderRequest, PlaceOrderResponse
from app.service import build_checkout_response, build_place_order_response

router = APIRouter(prefix="/api/v1/checkout", tags=["Checkout"])


async def checkout_from_cart(
    x_user_id: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
) -> CheckoutResponse:
    cart = await get_cart_from_cart_service(x_user_id=x_user_id, x_session_id=x_session_id)
    loyalty_profile = await get_loyalty_profile(x_user_id=x_user_id, x_session_id=x_session_id)
    available_points = None
    if loyalty_profile and isinstance(loyalty_profile, dict):
        available_points = loyalty_profile.get("current_points")
    return build_checkout_response(cart, available_points=available_points)


async def _build_quote(
    *,
    checkout: CheckoutResponse,
    payload: CheckoutQuoteRequest,
    x_user_id: str | None,
    x_session_id: str | None,
) -> CheckoutQuoteResponse:
    coupon_discount = 0.0
    points_discount = 0.0
    points_redeemed = 0
    coupon_message = None
    points_message = None

    if payload.coupon_code:
        coupon_quote = await quote_coupon(
            coupon_code=payload.coupon_code,
            cart_id=checkout.cart_id,
            subtotal=checkout.summary.items_total,
            shipping_fee=checkout.summary.shipping_fee,
            x_user_id=x_user_id,
            x_session_id=x_session_id,
        )
        if coupon_quote and coupon_quote.get("valid"):
            coupon_discount = float(coupon_quote.get("discount_amount", 0) or 0)
            coupon_message = str(coupon_quote.get("message") or "Coupon applied successfully")
        elif coupon_quote:
            coupon_message = str(coupon_quote.get("message") or "Coupon is not eligible for this cart")
        else:
            coupon_message = "Coupon validation is temporarily unavailable"

    subtotal_after_coupon = max(checkout.summary.items_total - coupon_discount, 0)
    if payload.points_to_redeem > 0:
        points_quote = await quote_redeem_points(
            cart_id=checkout.cart_id,
            requested_points=payload.points_to_redeem,
            currency=checkout.currency,
            subtotal=subtotal_after_coupon,
            x_user_id=x_user_id,
            x_session_id=x_session_id,
        )
        if points_quote and points_quote.get("allowed"):
            points_redeemed = int(points_quote.get("redeemable_points", 0) or 0)
            points_discount = float(points_quote.get("discount_amount", 0) or 0)
            points_message = "Points applied successfully"
        elif points_quote:
            notes = points_quote.get("rule_notes") or []
            if isinstance(notes, list) and notes:
                points_message = f"Points could not be applied: {', '.join(str(note) for note in notes)}"
            else:
                points_message = "Points could not be applied for this cart"
        else:
            points_message = "Points validation is temporarily unavailable"

    gross_total = checkout.summary.items_total + checkout.summary.shipping_fee
    total_discount = min(coupon_discount + points_discount, gross_total)
    order_total = max(gross_total - total_discount, 0)

    return CheckoutQuoteResponse(
        cart_id=checkout.cart_id,
        currency=checkout.currency,
        items_total=float(checkout.summary.items_total),
        shipping_fee=float(checkout.summary.shipping_fee),
        coupon_discount=round(coupon_discount, 2),
        points_discount=round(points_discount, 2),
        total_discount=round(total_discount, 2),
        order_total=round(order_total, 2),
        coupon_code=payload.coupon_code if coupon_discount > 0 else None,
        coupon_message=coupon_message,
        points_redeemed=points_redeemed,
        points_message=points_message,
        points_to_earn=int(checkout.summary.points_to_earn),
        available_points=int(checkout.summary.available_points),
    )


@router.get("", response_model=CheckoutResponse)
async def get_checkout(checkout: CheckoutResponse = Depends(checkout_from_cart)):
    return checkout


@router.post("/quote", response_model=CheckoutQuoteResponse)
async def get_checkout_quote(
    payload: CheckoutQuoteRequest,
    checkout: CheckoutResponse = Depends(checkout_from_cart),
    x_user_id: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
):
    if not checkout.items:
        raise HTTPException(status_code=400, detail="Cannot quote an empty cart")
    return await _build_quote(
        checkout=checkout,
        payload=payload,
        x_user_id=x_user_id,
        x_session_id=x_session_id,
    )


@router.post("/place-order", response_model=PlaceOrderResponse, status_code=201)
async def place_order(
    payload: PlaceOrderRequest | None = None,
    checkout: CheckoutResponse = Depends(checkout_from_cart),
    x_user_id: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
    db: Session | None = Depends(get_db),
):
    if not checkout.items:
        raise HTTPException(status_code=400, detail="Cannot place an order with an empty cart")

    payload = payload or PlaceOrderRequest()

    quote_payload = CheckoutQuoteRequest(
        coupon_code=payload.coupon_code,
        points_to_redeem=max(0, payload.points_to_redeem),
    )
    quote = await _build_quote(
        checkout=checkout,
        payload=quote_payload,
        x_user_id=x_user_id,
        x_session_id=x_session_id,
    )

    order_id = f"ORD-{uuid4().hex[:12].upper()}"
    base_key = payload.idempotency_key or f"checkout-{order_id.lower()}"
    lock_ref = f"checkout-{checkout.cart_id}-{order_id.lower()}"

    coupon_locked = False
    points_committed = False
    try:
        if quote.coupon_code:
            lock_result = await lock_coupon(
                coupon_code=quote.coupon_code,
                lock_ref=lock_ref,
                idempotency_key=f"{base_key}-coupon-lock",
                x_user_id=x_user_id,
                x_session_id=x_session_id,
            )
            if not lock_result:
                raise RuntimeError("coupon_lock_failed")
            coupon_locked = True

        if quote.points_redeemed > 0:
            redeem_result = await commit_redeem_points(
                order_id=order_id,
                cart_id=checkout.cart_id,
                points_to_redeem=quote.points_redeemed,
                idempotency_key=f"{base_key}-points-commit",
                x_user_id=x_user_id,
                x_session_id=x_session_id,
            )
            if not redeem_result or redeem_result.get("status") == "REJECTED":
                raise RuntimeError("points_commit_failed")
            points_committed = True

        response = build_place_order_response(
            checkout,
            order_id=order_id,
            coupon_code=quote.coupon_code,
            coupon_discount=quote.coupon_discount,
            points_redeemed=quote.points_redeemed,
        )

        if quote.coupon_code:
            coupon_redeem_result = await redeem_coupon(
                coupon_code=quote.coupon_code,
                order_id=order_id,
                discount_amount=quote.coupon_discount,
                idempotency_key=f"{base_key}-coupon-redeem",
                x_user_id=x_user_id,
                x_session_id=x_session_id,
            )
            if not coupon_redeem_result:
                raise RuntimeError("coupon_redeem_failed")

        await earn_order_points(
            order_id=order_id,
            base_points=max(0, int(checkout.summary.points_to_earn)),
            tier_multiplier=1.0,
            idempotency_key=f"{base_key}-points-earn",
            x_user_id=x_user_id,
            x_session_id=x_session_id,
        )

        # Persist order to CloudSQL
        if db is not None:
            try:
                db_order = Order(
                    order_id=order_id,
                    user_id=x_user_id,
                    session_id=x_session_id,
                    currency=checkout.currency,
                    items_total=float(checkout.summary.items_total),
                    shipping_fee=float(checkout.summary.shipping_fee),
                    coupon_discount=float(quote.coupon_discount),
                    points_discount=float(quote.points_discount),
                    order_total=float(quote.order_total),
                    coupon_code=quote.coupon_code,
                    points_redeemed=int(quote.points_redeemed),
                )
                db.add(db_order)
                db.flush()
                for item in checkout.items:
                    db.add(OrderItem(
                        order_id=db_order.id,
                        product_id=item.product_id,
                        product_name=item.product_name,
                        product_image_url=item.product_image_url,
                        unit_price=float(item.unit_price),
                        currency=item.currency,
                        quantity=item.quantity,
                        seller_name=item.seller_name,
                    ))
                db.commit()
            except Exception as db_exc:  # noqa: BLE001
                db.rollback()
                import logging
                logging.getLogger("checkout-service").warning("Order DB persist failed: %s", db_exc)

        # Clear the cart on the backend — do not rely on the frontend to do this
        await clear_cart_after_order(x_user_id=x_user_id, x_session_id=x_session_id)

        return response
    except Exception as exc:  # noqa: BLE001
        if points_committed and quote.points_redeemed > 0:
            await release_redeemed_points(
                order_id=order_id,
                points_to_release=quote.points_redeemed,
                idempotency_key=f"{base_key}-points-release",
                x_user_id=x_user_id,
                x_session_id=x_session_id,
            )
        if coupon_locked and quote.coupon_code:
            await release_coupon(
                coupon_code=quote.coupon_code,
                lock_ref=lock_ref,
                x_user_id=x_user_id,
                x_session_id=x_session_id,
            )
        raise HTTPException(status_code=502, detail=f"Failed to place order transactionally: {exc}")


@router.get("/orders", response_model=OrderHistoryResponse)
async def get_order_history(
    x_user_id: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
    db: Session | None = Depends(get_db),
):
    """Return all past orders for the current user or session."""
    if db is None:
        return OrderHistoryResponse(orders=[])
    query = db.query(Order)
    if x_user_id:
        query = query.filter(Order.user_id == x_user_id)
    elif x_session_id:
        query = query.filter(Order.session_id == x_session_id)
    else:
        return OrderHistoryResponse(orders=[])
    rows = query.order_by(Order.placed_at.desc()).limit(50).all()
    orders = []
    for row in rows:
        orders.append(OrderHistoryItem(
            order_id=row.order_id,
            placed_at=row.placed_at.isoformat() + "Z",
            currency=row.currency,
            items_total=row.items_total,
            shipping_fee=row.shipping_fee,
            coupon_discount=row.coupon_discount,
            points_discount=row.points_discount,
            order_total=row.order_total,
            coupon_code=row.coupon_code,
            points_redeemed=row.points_redeemed,
            items=[
                {
                    "product_id": it.product_id,
                    "name": it.product_name,
                    "image": it.product_image_url,
                    "unit_price": it.unit_price,
                    "currency": it.currency,
                    "quantity": it.quantity,
                    "seller_name": it.seller_name,
                }
                for it in row.items
            ],
        ))
    return OrderHistoryResponse(orders=orders)