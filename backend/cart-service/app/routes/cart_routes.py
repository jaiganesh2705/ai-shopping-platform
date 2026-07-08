from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import CartItem
from app.recommendation_client import log_cart_signal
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
    response = build_cart_response(cart)
    log_cart_signal(
        product_id=payload.product_id,
        event_type="add",
        quantity=payload.quantity,
        x_user_id=x_user_id,
        x_session_id=x_session_id,
        cart_subtotal=response.summary.subtotal,
    )
    return response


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

    product_id = item.product_id
    previous_quantity = item.quantity

    if payload.quantity == 0:
        db.delete(item)
        signal_type = "remove"
        signal_qty = previous_quantity
    else:
        item.quantity = payload.quantity
        signal_type = "update_qty"
        signal_qty = payload.quantity
    touch_cart(cart)
    db.commit()
    db.refresh(cart)
    response = build_cart_response(cart)
    log_cart_signal(
        product_id=product_id,
        event_type=signal_type,
        quantity=signal_qty,
        x_user_id=x_user_id,
        x_session_id=x_session_id,
        cart_subtotal=response.summary.subtotal,
    )
    return response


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

    product_id = item.product_id
    removed_quantity = item.quantity

    db.delete(item)
    touch_cart(cart)
    db.commit()
    db.refresh(cart)
    response = build_cart_response(cart)
    log_cart_signal(
        product_id=product_id,
        event_type="remove",
        quantity=removed_quantity,
        x_user_id=x_user_id,
        x_session_id=x_session_id,
        cart_subtotal=response.summary.subtotal,
    )
    return response


@router.delete("", response_model=ClearCartResponse)
def clear_cart(
    db: Session = Depends(get_db),
    x_user_id: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
):
    cart = current_cart(db, x_user_id, x_session_id)
    removed_items = [item for item in cart.items if item.is_active]
    deleted_items = len(removed_items)
    for item in list(removed_items):
        db.delete(item)
    touch_cart(cart)
    db.commit()

    for item in removed_items:
        log_cart_signal(
            product_id=item.product_id,
            event_type="clear",
            quantity=item.quantity,
            x_user_id=x_user_id,
            x_session_id=x_session_id,
            cart_subtotal=0,
        )

    return ClearCartResponse(cart_id=cart.id, deleted_items=deleted_items)