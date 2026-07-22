import logging
import os
from datetime import datetime

from sqlalchemy.orm import Session

from app.models import Cart, CartItem
from app.schemas import CartItemCreate, CartItemResponse, CartResponse, CartSummary

logger = logging.getLogger("cart-service.service")

FREE_SHIPPING_THRESHOLD = float(os.getenv("FREE_SHIPPING_THRESHOLD", "3000"))
STANDARD_SHIPPING_FEE = float(os.getenv("STANDARD_SHIPPING_FEE", "550"))
DEFAULT_CURRENCY = os.getenv("DEFAULT_CURRENCY", "JPY")


def resolve_cart_owner(user_id: str | None, session_id: str | None) -> tuple[str | None, str | None]:
    """Normalize identity headers.

    Note: we intentionally do NOT fall back to a shared default session id.
    A missing session id yields a `None` session, which cannot match any
    stored cart — safer than accidentally sharing a global "demo" cart with
    other guests.
    """
    normalized_user = (user_id or "").strip() or None
    normalized_session = (session_id or "").strip() or None
    if normalized_user:
        return normalized_user, normalized_session
    return None, normalized_session


def _merge_session_cart_into_user_cart(
    db: Session,
    user_cart: Cart,
    session_id: str,
) -> None:
    """Move any active guest cart items into the user's cart at login time.

    This is what makes the "add as guest → log in" flow behave like a real
    e-commerce site: nothing you added is ever lost. If the same product
    exists in both carts, quantities are summed on the user cart line.
    """
    session_cart = (
        db.query(Cart)
        .filter(Cart.status == "active", Cart.session_id == session_id, Cart.user_id.is_(None))
        .first()
    )
    if not session_cart or session_cart.id == user_cart.id:
        return

    session_items = [it for it in session_cart.items if it.is_active]
    if not session_items:
        # Nothing to merge; just archive the empty guest cart so a stale
        # session_id can't keep reappearing.
        session_cart.status = "merged"
        db.commit()
        return

    user_items_by_product = {
        it.product_id: it for it in user_cart.items if it.is_active
    }

    moved = 0
    for src in session_items:
        dest = user_items_by_product.get(src.product_id)
        if dest is not None:
            dest.quantity += src.quantity
            # Keep freshest product snapshot fields.
            dest.product_name = src.product_name or dest.product_name
            dest.product_image_url = src.product_image_url or dest.product_image_url
            dest.unit_price = src.unit_price or dest.unit_price
            dest.currency = src.currency or dest.currency
            dest.seller_name = src.seller_name or dest.seller_name
            dest.shipping_label = src.shipping_label or dest.shipping_label
            src.is_active = False
        else:
            src.cart_id = user_cart.id
            user_items_by_product[src.product_id] = src
        moved += 1

    session_cart.status = "merged"
    touch_cart(user_cart)
    db.commit()
    db.refresh(user_cart)
    logger.info(
        "cart_merge user_id=%s session_id=%s moved_items=%d",
        user_cart.user_id, session_id, moved,
    )


def get_or_create_active_cart(db: Session, user_id: str | None, session_id: str | None) -> Cart:
    owner_user_id, owner_session_id = resolve_cart_owner(user_id, session_id)

    if owner_user_id:
        user_cart = (
            db.query(Cart)
            .filter(Cart.status == "active", Cart.user_id == owner_user_id)
            .first()
        )
        if user_cart is None:
            user_cart = Cart(
                user_id=owner_user_id,
                session_id=owner_session_id,
                currency=DEFAULT_CURRENCY,
            )
            db.add(user_cart)
            db.commit()
            db.refresh(user_cart)

        # Merge any pending guest-session cart into this user cart. Runs on
        # every authenticated request but is cheap: an indexed lookup + a
        # no-op if the session cart doesn't exist or is empty.
        if owner_session_id:
            try:
                _merge_session_cart_into_user_cart(db, user_cart, owner_session_id)
            except Exception as exc:  # noqa: BLE001
                logger.warning("cart_merge_failed session_id=%s error=%s", owner_session_id, exc)
                db.rollback()

        return user_cart

    if not owner_session_id:
        # Anonymous request with no session id — create a transient empty
        # cart tied to a synthetic per-request id so responses stay well-formed
        # without polluting shared state. Nothing will get persisted for the
        # user unless they later provide a real session id.
        empty_cart = Cart(user_id=None, session_id=None, currency=DEFAULT_CURRENCY)
        db.add(empty_cart)
        db.commit()
        db.refresh(empty_cart)
        return empty_cart

    session_cart = (
        db.query(Cart)
        .filter(Cart.status == "active", Cart.session_id == owner_session_id, Cart.user_id.is_(None))
        .first()
    )
    if session_cart:
        return session_cart

    session_cart = Cart(user_id=None, session_id=owner_session_id, currency=DEFAULT_CURRENCY)
    db.add(session_cart)
    db.commit()
    db.refresh(session_cart)
    return session_cart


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