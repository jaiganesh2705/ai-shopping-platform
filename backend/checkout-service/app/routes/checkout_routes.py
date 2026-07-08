from fastapi import APIRouter, Depends, Header, HTTPException

from app.cart_client import get_cart_from_cart_service
from app.schemas import CheckoutResponse, PlaceOrderResponse
from app.service import build_checkout_response, build_place_order_response

router = APIRouter(prefix="/api/v1/checkout", tags=["Checkout"])


async def checkout_from_cart(
    x_user_id: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
) -> CheckoutResponse:
    cart = await get_cart_from_cart_service(x_user_id=x_user_id, x_session_id=x_session_id)
    return build_checkout_response(cart)


@router.get("", response_model=CheckoutResponse)
async def get_checkout(checkout: CheckoutResponse = Depends(checkout_from_cart)):
    return checkout


@router.post("/place-order", response_model=PlaceOrderResponse, status_code=201)
async def place_order(checkout: CheckoutResponse = Depends(checkout_from_cart)):
    if not checkout.items:
        raise HTTPException(status_code=400, detail="Cannot place an order with an empty cart")
    return build_place_order_response(checkout)