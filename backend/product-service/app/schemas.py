from typing import Literal

from pydantic import BaseModel, Field


class CategoryNode(BaseModel):
    id: int
    name: str
    slug: str
    thumbnail_url: str | None = None


class CategoryItem(BaseModel):
    id: int
    name: str
    slug: str
    thumbnail_url: str | None = None
    sub_categories: list[CategoryNode]


class CategoriesResponse(BaseModel):
    version: str = "v1"
    items: list[CategoryItem]


class ProductImageResponse(BaseModel):
    id: int
    image_url: str
    alt_text: str | None = None
    is_primary: bool


class ProductListItem(BaseModel):
    id: int
    sku: str
    title: str
    short_description: str | None = None
    brand: str | None = None
    currency: str
    price: float
    compare_at_price: float | None = None
    rating_avg: float
    rating_count: int
    stock_qty: int
    is_featured: bool
    category_name: str | None = None
    category_slug: str | None = None
    primary_image_url: str | None = None


class ProductListResponse(BaseModel):
    version: str = "v1"
    items: list[ProductListItem]
    total_count: int
    limit: int
    offset: int
    has_next: bool
    selected_category_slug: str | None = None


class SimilarProductItem(BaseModel):
    id: int
    sku: str
    title: str
    currency: str
    price: float
    category_slug: str | None = None
    image_url: str | None = None
    relation_type: str = "similar"


class ProductDetailResponse(BaseModel):
    version: str = "v1"
    id: int
    sku: str
    title: str
    short_description: str | None = None
    description: str | None = None
    brand: str | None = None
    currency: str
    price: float
    compare_at_price: float | None = None
    stock_qty: int
    is_active: bool
    is_featured: bool
    rating_avg: float
    rating_count: int
    category_id: int | None = None
    category_name: str | None = None
    category_slug: str | None = None
    images: list[ProductImageResponse]
    similar_products: list[SimilarProductItem]


class AiIntentRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=500)


class AiIntentPayload(BaseModel):
    intent: str
    categories: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    price_hint: Literal["budget", "mid", "premium", "unspecified"] = "unspecified"


class AiIntentResponse(BaseModel):
    version: str = "v1"
    query: str
    payload: AiIntentPayload
    source: Literal["gemini", "fallback"]
    fallback_used: bool = False
    latency_ms: float
