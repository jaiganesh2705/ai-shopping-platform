from datetime import datetime

from pydantic import BaseModel


class DeliveryAddress(BaseModel):
    name: str
    postal_code: str
    address_line: str


class PaymentMethod(BaseModel):
    type: str
    last4: str


class ShippingOption(BaseModel):
    id: str
    label: str
    estimated_delivery: str
    fee: float
    selected: bool


class CheckoutItem(BaseModel):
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


class CheckoutSummary(BaseModel):
    items_total: float
    shipping_fee: float
    discount_amount: float
    points_to_earn: int
    available_points: int
    order_total: float


class CheckoutResponse(BaseModel):
    cart_id: int
    currency: str
    items: list[CheckoutItem]
    delivery_address: DeliveryAddress
    payment_method: PaymentMethod
    shipping_options: list[ShippingOption]
    summary: CheckoutSummary


class CheckoutQuoteRequest(BaseModel):
    coupon_code: str | None = None
    points_to_redeem: int = 0


class CheckoutQuoteResponse(BaseModel):
    cart_id: int
    currency: str
    items_total: float
    shipping_fee: float
    coupon_discount: float
    points_discount: float
    total_discount: float
    order_total: float
    coupon_code: str | None = None
    coupon_message: str | None = None
    points_redeemed: int = 0
    points_message: str | None = None
    points_to_earn: int
    available_points: int


class PlaceOrderRequest(BaseModel):
    coupon_code: str | None = None
    points_to_redeem: int = 0
    idempotency_key: str | None = None


class PlaceOrderResponse(BaseModel):
    order_id: str
    status: str
    placed_at: datetime
    checkout: CheckoutResponse
    coupon_code: str | None = None
    coupon_discount: float = 0
    points_redeemed: int = 0


class OrderHistoryItem(BaseModel):
    order_id: str
    placed_at: str
    currency: str
    items_total: float
    shipping_fee: float
    coupon_discount: float
    points_discount: float
    order_total: float
    coupon_code: str | None = None
    points_redeemed: int = 0
    items: list[dict]


class OrderHistoryResponse(BaseModel):
    orders: list[OrderHistoryItem]