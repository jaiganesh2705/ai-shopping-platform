import os
from datetime import datetime

from sqlalchemy.orm import Session

from app.models import Cart, CartItem
from app.schemas import CartItemCreate, CartItemResponse, CartResponse, CartSummary

FREE_SHIPPING_THRESHOLD = float(os.getenv("FREE_SHIPPING_THRESHOLD", "3000"))
STANDARD_SHIPPING_FEE = float(os.getenv("STANDARD_SHIPPING_FEE", "550"))
DEFAULT_CURRENCY = os.getenv("DEFAULT_CURRENCY", "JPY")
DEFAULT_SESSION_ID = "local-demo-session"


def resolve_cart_owner(user_id: str | None, session_id: str | None) -> tuple[str | None, str | None]:
    if user_id:
        return user_id, session_id
    return None, session_id or DEFAULT_SESSION_ID


def get_or_create_active_cart(db: Session, user_id: str | None, session_id: str | None) -> Cart:
    owner_user_id, owner_session_id = resolve_cart_owner(user_id, session_id)
    query = db.query(Cart).filter(Cart.status == "active")
    if owner_user_id:
        query = query.filter(Cart.user_id == owner_user_id)
    else:
        query = query.filter(Cart.session_id == owner_session_id)

    cart = query.first()
    if cart:
        return cart

    cart = Cart(user_id=owner_user_id, session_id=owner_session_id, currency=DEFAULT_CURRENCY)
    db.add(cart)
    db.commit()
    db.refresh(cart)
    return cart


def touch_cart(cart: Cart) -> None:
    cart.updated_at = datetime.utcnow()


def add_item_to_cart(db: Session, cart: Cart, payload: CartItemCreate) -> CartItem:
    existing = (
        db.query(CartItem)
        .filter(
            CartItem.cart_id == cart.id,
            CartItem.product_id == payload.product_id,
            CartItem.is_active.is_(True),
        )
        .first()
    )
    if existing:
        existing.quantity += payload.quantity
        existing.product_name = payload.product_name
        existing.product_image_url = payload.product_image_url
        existing.unit_price = payload.unit_price
        existing.currency = payload.currency
        existing.seller_name = payload.seller_name
        existing.shipping_label = payload.shipping_label
        touch_cart(cart)
        db.commit()
        db.refresh(existing)
        return existing

    item = CartItem(
        cart_id=cart.id,
        product_id=payload.product_id,
        product_name=payload.product_name,
        product_image_url=payload.product_image_url,
        unit_price=payload.unit_price,
        currency=payload.currency,
        quantity=payload.quantity,
        seller_name=payload.seller_name,
        shipping_label=payload.shipping_label,
    )
    cart.currency = payload.currency or cart.currency
    touch_cart(cart)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def active_items(cart: Cart) -> list[CartItem]:
    return [item for item in cart.items if item.is_active]


def build_cart_response(cart: Cart) -> CartResponse:
    items = active_items(cart)
    subtotal = sum(item.unit_price * item.quantity for item in items)
    shipping_fee = 0 if not items or subtotal >= FREE_SHIPPING_THRESHOLD else STANDARD_SHIPPING_FEE
    remaining = max(FREE_SHIPPING_THRESHOLD - subtotal, 0)
    total = subtotal + shipping_fee if items else 0
    item_count = sum(item.quantity for item in items)

    return CartResponse(
        cart_id=cart.id,
        user_id=cart.user_id,
        session_id=cart.session_id,
        status=cart.status,
        currency=cart.currency,
        items=[
            CartItemResponse(
                cart_item_id=item.id,
                product_id=item.product_id,
                product_name=item.product_name,
                product_image_url=item.product_image_url,
                unit_price=item.unit_price,
                currency=item.currency,
                quantity=item.quantity,
                seller_name=item.seller_name,
                shipping_label=item.shipping_label,
                line_total=item.unit_price * item.quantity,
                created_at=item.created_at,
                updated_at=item.updated_at,
            )
            for item in items
        ],
        summary=CartSummary(
            item_count=item_count,
            subtotal=subtotal,
            shipping_fee=shipping_fee,
            free_shipping_threshold=FREE_SHIPPING_THRESHOLD,
            remaining_for_free_shipping=remaining,
            points_to_earn=int(subtotal // 100) if items else 0,
            total=total,
        ),
        created_at=cart.created_at,
        updated_at=cart.updated_at,
    )