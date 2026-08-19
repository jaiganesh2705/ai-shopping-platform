import os
from datetime import datetime
from uuid import uuid4

from app.schemas import (
    CheckoutItem,
    CheckoutResponse,
    CheckoutSummary,
    DeliveryAddress,
    PaymentMethod,
    PlaceOrderResponse,
    ShippingOption,
)

# Fallback used only when loyalty service is unreachable AND explicit fallback is enabled.
# Set to 0 by default to avoid showing phantom points that cannot actually be redeemed.
DEFAULT_AVAILABLE_POINTS = int(os.getenv("AVAILABLE_POINTS", "0"))


def build_checkout_response(cart: dict, available_points: int | None = None) -> CheckoutResponse:
    cart_summary = cart.get("summary", {})
    items = [CheckoutItem(**item) for item in cart.get("items", [])]
    shipping_fee = float(cart_summary.get("shipping_fee", 0) or 0)
    items_total = float(cart_summary.get("subtotal", 0) or 0)
    order_total = float(cart_summary.get("total", 0) or 0)

    return CheckoutResponse(
        cart_id=cart["cart_id"],
        currency=cart.get("currency", "JPY"),
        items=items,
        delivery_address=DeliveryAddress(
            name="SHIRO FUKADA",
            postal_code="260-0001",
            address_line="Gifu-ken, 1000 Shimmachi Chuo-ku, Japan",
        ),
        payment_method=PaymentMethod(type="Visa", last4="8845"),
        shipping_options=[
            ShippingOption(id="fast", label="Fast", estimated_delivery="Tomorrow, Jul 2", fee=0, selected=True),
            ShippingOption(id="pick_date", label="Pick your date", estimated_delivery="Friday, Jul 3", fee=0, selected=False),
        ],
        summary=CheckoutSummary(
            items_total=items_total,
            shipping_fee=shipping_fee,
            discount_amount=0,
            points_to_earn=int(cart_summary.get("points_to_earn", 0) or 0),
            available_points=DEFAULT_AVAILABLE_POINTS if available_points is None else int(available_points),
            order_total=order_total,
        ),
    )


def build_place_order_response(
    checkout: CheckoutResponse,
    *,
    order_id: str | None = None,
    coupon_code: str | None = None,
    coupon_discount: float = 0,
    points_redeemed: int = 0,
) -> PlaceOrderResponse:
    return PlaceOrderResponse(
        order_id=order_id or f"ORD-{uuid4().hex[:12].upper()}",
        status="placed",
        placed_at=datetime.utcnow(),
        checkout=checkout,
        coupon_code=coupon_code,
        coupon_discount=float(coupon_discount),
        points_redeemed=int(points_redeemed),
    )