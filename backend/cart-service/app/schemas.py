from datetime import datetime

from pydantic import BaseModel, Field


class CartItemCreate(BaseModel):
    product_id: int
    product_name: str = Field(min_length=1, max_length=255)
    product_image_url: str | None = None
    unit_price: float = Field(ge=0)
    currency: str = "JPY"
    quantity: int = Field(default=1, ge=1)
    seller_name: str | None = "HomeDeco"
    shipping_label: str | None = "FREE delivery Tomorrow 5AM - 1PM"


class CartItemUpdate(BaseModel):
    quantity: int = Field(ge=0)


class CartItemResponse(BaseModel):
    cart_item_id: int
    product_id: int
    product_name: str
    product_image_url: str | None
    unit_price: float
    currency: str
    quantity: int
    seller_name: str | None
    shipping_label: str | None
    line_total: float
    created_at: datetime
    updated_at: datetime


class CartSummary(BaseModel):
    item_count: int
    subtotal: float
    shipping_fee: float
    free_shipping_threshold: float
    remaining_for_free_shipping: float
    points_to_earn: int
    total: float


class CartResponse(BaseModel):
    cart_id: int
    user_id: str | None
    session_id: str | None
    status: str
    currency: str
    items: list[CartItemResponse]
    summary: CartSummary
    created_at: datetime
    updated_at: datetime


class ClearCartResponse(BaseModel):
    cart_id: int
    deleted_items: int