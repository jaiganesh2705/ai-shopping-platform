"""Wishlist routes for cart-service.

Manages user wishlists (favorites). Supports guest sessions with automatic
merge into user account on login (via /merge-session endpoint).
"""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Cart, CartItem, Wishlist, WishlistItem

router = APIRouter(prefix="/api/v1/wishlist", tags=["wishlist"])


# ─── Pydantic Schemas ────────────────────────────────────────────────────────
class WishlistItemOut(BaseModel):
    id: int
    product_id: int
    product_name: str
    product_image_url: Optional[str] = None
    product_price: float
    currency: str = "JPY"
    variant_label: Optional[str] = None
    added_at: datetime

    class Config:
        from_attributes = True


class WishlistOut(BaseModel):
    wishlist_id: int
    item_count: int
    currency: str = "JPY"
    items: list[WishlistItemOut]


class WishlistAddRequest(BaseModel):
    product_id: int
    product_name: str
    product_image_url: Optional[str] = None
    product_price: float = Field(ge=0)
    currency: str = "JPY"
    variant_label: Optional[str] = None


class WishlistMergeRequest(BaseModel):
    session_id: str


class SimpleStatusResponse(BaseModel):
    status: str
    message: str = ""


# ─── Helpers ─────────────────────────────────────────────────────────────────
def _get_or_create_wishlist(
    db: Session,
    *,
    user_id: str | None,
    session_id: str | None,
) -> Wishlist:
    """Fetch active wishlist by user_id (preferred) or session_id."""
    if not user_id and not session_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either user_id or session_id header is required",
        )

    query = db.query(Wishlist).filter(Wishlist.status == "active")
    if user_id:
        wishlist = query.filter(Wishlist.user_id == user_id).first()
    else:
        wishlist = query.filter(Wishlist.session_id == session_id).first()

    if wishlist:
        return wishlist

    wishlist = Wishlist(
        user_id=user_id,
        session_id=session_id if not user_id else None,
        status="active",
    )
    db.add(wishlist)
    db.commit()
    db.refresh(wishlist)
    return wishlist


def _serialize(wishlist: Wishlist) -> WishlistOut:
    active_items = [it for it in wishlist.items if it.is_active]
    return WishlistOut(
        wishlist_id=wishlist.id,
        item_count=len(active_items),
        currency="JPY",
        items=[WishlistItemOut.model_validate(it) for it in active_items],
    )


# ─── Endpoints ───────────────────────────────────────────────────────────────
@router.get("", response_model=WishlistOut)
def get_wishlist(
    x_user_id: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    """Return the current user's/session's wishlist."""
    wishlist = _get_or_create_wishlist(db, user_id=x_user_id, session_id=x_session_id)
    return _serialize(wishlist)


@router.post("/items", response_model=WishlistOut, status_code=status.HTTP_201_CREATED)
def add_to_wishlist(
    payload: WishlistAddRequest,
    x_user_id: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    """Add a product to the wishlist. Idempotent - re-adding is a no-op."""
    wishlist = _get_or_create_wishlist(db, user_id=x_user_id, session_id=x_session_id)

    existing = (
        db.query(WishlistItem)
        .filter(
            WishlistItem.wishlist_id == wishlist.id,
            WishlistItem.product_id == payload.product_id,
        )
        .first()
    )
    if existing:
        # Re-activate if soft-deleted, keep other fields fresh
        existing.is_active = True
        existing.product_name = payload.product_name
        existing.product_image_url = payload.product_image_url
        existing.product_price = payload.product_price
        existing.currency = payload.currency
        existing.variant_label = payload.variant_label
    else:
        new_item = WishlistItem(
            wishlist_id=wishlist.id,
            product_id=payload.product_id,
            product_name=payload.product_name,
            product_image_url=payload.product_image_url,
            product_price=payload.product_price,
            currency=payload.currency,
            variant_label=payload.variant_label,
            is_active=True,
        )
        db.add(new_item)

    wishlist.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(wishlist)
    return _serialize(wishlist)


@router.delete("/items/{product_id}", response_model=WishlistOut)
def remove_from_wishlist(
    product_id: int,
    x_user_id: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    """Remove a product from the wishlist."""
    wishlist = _get_or_create_wishlist(db, user_id=x_user_id, session_id=x_session_id)

    item = (
        db.query(WishlistItem)
        .filter(
            WishlistItem.wishlist_id == wishlist.id,
            WishlistItem.product_id == product_id,
        )
        .first()
    )
    if item:
        db.delete(item)
        wishlist.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(wishlist)

    return _serialize(wishlist)


@router.post("/items/{product_id}/move-to-cart", response_model=SimpleStatusResponse)
def move_to_cart(
    product_id: int,
    x_user_id: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    """Move a wishlist item to the active cart (add to cart, remove from wishlist)."""
    wishlist = _get_or_create_wishlist(db, user_id=x_user_id, session_id=x_session_id)
    item = (
        db.query(WishlistItem)
        .filter(
            WishlistItem.wishlist_id == wishlist.id,
            WishlistItem.product_id == product_id,
            WishlistItem.is_active.is_(True),
        )
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Item not in wishlist")

    # Find or create cart
    cart_query = db.query(Cart).filter(Cart.status == "active")
    if x_user_id:
        cart = cart_query.filter(Cart.user_id == x_user_id).first()
    else:
        cart = cart_query.filter(Cart.session_id == x_session_id).first()

    if not cart:
        cart = Cart(
            user_id=x_user_id,
            session_id=x_session_id if not x_user_id else None,
            status="active",
        )
        db.add(cart)
        db.commit()
        db.refresh(cart)

    # Add or increment cart item
    cart_item = (
        db.query(CartItem)
        .filter(
            CartItem.cart_id == cart.id,
            CartItem.product_id == product_id,
            CartItem.is_active.is_(True),
        )
        .first()
    )
    if cart_item:
        cart_item.quantity += 1
    else:
        cart_item = CartItem(
            cart_id=cart.id,
            product_id=item.product_id,
            product_name=item.product_name,
            product_image_url=item.product_image_url,
            unit_price=item.product_price,
            currency=item.currency,
            quantity=1,
            is_active=True,
        )
        db.add(cart_item)

    # Remove from wishlist
    db.delete(item)
    db.commit()

    return SimpleStatusResponse(status="MOVED", message="Item moved to cart")


@router.post("/merge-session", response_model=WishlistOut)
def merge_session_wishlist(
    payload: WishlistMergeRequest,
    x_user_id: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    """Merge a guest session's wishlist into the logged-in user's wishlist.

    Called from frontend after successful login/registration.
    Deduplicates by product_id. Idempotent.
    """
    if not x_user_id:
        raise HTTPException(status_code=400, detail="X-User-Id header required")

    session_id = (payload.session_id or "").strip()
    if not session_id:
        return _serialize(_get_or_create_wishlist(db, user_id=x_user_id, session_id=None))

    session_wl = (
        db.query(Wishlist)
        .filter(Wishlist.session_id == session_id, Wishlist.status == "active")
        .first()
    )
    user_wl = _get_or_create_wishlist(db, user_id=x_user_id, session_id=None)

    if not session_wl or session_wl.id == user_wl.id:
        return _serialize(user_wl)

    # Move all session wishlist items to user wishlist (dedupe by product_id)
    existing_product_ids = {
        it.product_id for it in user_wl.items if it.is_active
    }
    for item in list(session_wl.items):
        if not item.is_active:
            continue
        if item.product_id in existing_product_ids:
            # Already in user wishlist - just soft-delete session copy
            item.is_active = False
        else:
            item.wishlist_id = user_wl.id
            existing_product_ids.add(item.product_id)

    session_wl.status = "merged"
    session_wl.updated_at = datetime.utcnow()
    user_wl.updated_at = datetime.utcnow()

    db.commit()
    db.refresh(user_wl)
    return _serialize(user_wl)
