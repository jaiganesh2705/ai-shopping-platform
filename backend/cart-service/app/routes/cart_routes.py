from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import CartItem
from app.schemas import CartItemCreate, CartItemUpdate, CartResponse, ClearCartResponse
from app.service import add_item_to_cart, build_cart_response, get_or_create_active_cart, touch_cart

router = APIRouter(prefix="/api/v1/cart", tags=["Cart"])


def current_cart(db: Session, x_user_id: str | None, x_session_id: str | None):
    return get_or_create_active_cart(db, x_user_id, x_session_id)


@router.get("", response_model=CartResponse)
def get_cart(
    db: Session = Depends(get_db),
    x_user_id: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
):
    cart = current_cart(db, x_user_id, x_session_id)
    return build_cart_response(cart)


@router.post("/items", response_model=CartResponse, status_code=201)
def add_cart_item(
    payload: CartItemCreate,
    db: Session = Depends(get_db),
    x_user_id: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
):
    cart = current_cart(db, x_user_id, x_session_id)
    add_item_to_cart(db, cart, payload)
    db.refresh(cart)
    return build_cart_response(cart)


@router.patch("/items/{cart_item_id}", response_model=CartResponse)
def update_cart_item(
    cart_item_id: int,
    payload: CartItemUpdate,
    db: Session = Depends(get_db),
    x_user_id: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
):
    cart = current_cart(db, x_user_id, x_session_id)
    item = (
        db.query(CartItem)
        .filter(CartItem.id == cart_item_id, CartItem.cart_id == cart.id, CartItem.is_active.is_(True))
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Cart item not found")

    if payload.quantity == 0:
        db.delete(item)
    else:
        item.quantity = payload.quantity
    touch_cart(cart)
    db.commit()
    db.refresh(cart)
    return build_cart_response(cart)


@router.delete("/items/{cart_item_id}", response_model=CartResponse)
def delete_cart_item(
    cart_item_id: int,
    db: Session = Depends(get_db),
    x_user_id: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
):
    cart = current_cart(db, x_user_id, x_session_id)
    item = (
        db.query(CartItem)
        .filter(CartItem.id == cart_item_id, CartItem.cart_id == cart.id, CartItem.is_active.is_(True))
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Cart item not found")

    db.delete(item)
    touch_cart(cart)
    db.commit()
    db.refresh(cart)
    return build_cart_response(cart)


@router.delete("", response_model=ClearCartResponse)
def clear_cart(
    db: Session = Depends(get_db),
    x_user_id: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
):
    cart = current_cart(db, x_user_id, x_session_id)
    deleted_items = len([item for item in cart.items if item.is_active])
    for item in list(cart.items):
        db.delete(item)
    touch_cart(cart)
    db.commit()
    return ClearCartResponse(cart_id=cart.id, deleted_items=deleted_items)