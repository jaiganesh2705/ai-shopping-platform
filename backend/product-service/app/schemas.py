from typing import Any, Literal
from datetime import datetime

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


class ProductImageBatchRequest(BaseModel):
    product_ids: list[int] = Field(..., min_length=1, max_length=200)


class ProductImageBatchItem(BaseModel):
    product_id: int
    image_url: str | None = None


class ProductImageBatchResponse(BaseModel):
    items: list[ProductImageBatchItem]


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

class ProductReviewItem(BaseModel):
    id: int
    rating: int
    title: str | None = None
    review_text: str | None = None
    is_verified_purchase: bool
    helpful_count: int = 0
    created_at: datetime
    user_id: int | None = None

    class Config:
        from_attributes = True


class ProductReviewResponse(BaseModel):
    product_id: int
    reviews: list[ProductReviewItem]
    total_count: int
    average_rating: float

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
    # Real DB category display names the semantic labels resolved to.
    # Empty when no confident mapping was found; the frontend should prefer
    # this list over ``categories`` for the AI-assisted search banner so
    # what the shopper sees on cards matches the banner.
    resolved_categories: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    price_hint: Literal["budget", "mid", "premium", "unspecified"] = "unspecified"


class AiIntentResponse(BaseModel):
    version: str = "v1"
    query: str
    payload: AiIntentPayload
    source: Literal["gemini", "fallback"]
    fallback_used: bool = False
    latency_ms: float


# ============================================================================
# AI Shopping Concierge (chat) schemas
# ============================================================================

class AiChatMessage(BaseModel):
    """One turn in the conversation history."""

    role: Literal["user", "assistant"]
    content: str


class AiChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1000)
    history: list[AiChatMessage] = Field(default_factory=list, max_length=20)
    session_id: str | None = None
    # User-selected filters carried across turns (budget, style, categories, etc.).
    context: dict[str, Any] = Field(default_factory=dict)  # type: ignore[name-defined]


class AiChatChip(BaseModel):
    """A quick-reply chip suggested by the assistant."""

    id: str
    label: str
    kind: Literal["scenario", "category", "budget", "style", "action", "clarify"] = "clarify"


class AiChatProduct(BaseModel):
    """Product surfaced in the chat with AI reasoning."""

    id: int
    title: str
    brand: str | None = None
    currency: str
    price: float
    primary_image_url: str | None = None
    category_name: str | None = None
    ai_reason: str | None = None


class AiChatResponse(BaseModel):
    version: str = "v1"
    session_id: str
    reply: str
    chips: list[AiChatChip] = Field(default_factory=list)
    products: list[AiChatProduct] = Field(default_factory=list)
    show_products: bool = False
    intent: str | None = None
    detected_filters: dict[str, Any] = Field(default_factory=dict)  # type: ignore[name-defined]
    search_query: str | None = None
    source: Literal["gemini", "fallback"] = "fallback"
    fallback_used: bool = True
    latency_ms: float


class GenerateThemeRequest(BaseModel):
    description: str = Field(..., min_length=2, max_length=200)


class GenerateThemeResponse(BaseModel):
    theme_name: str
    palette: dict[str, str]
    source: str
    fallback_used: bool


class GenerateMascotRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=200)


class GenerateMascotResponse(BaseModel):
    character_name: str
    emoji: str
    tagline: str
    accent_color: str
    svg_code: str
    source: str
    fallback_used: bool


# ============================================================================
# Semantic Search Analytics Schemas
# ============================================================================

class LogSearchRequest(BaseModel):
    """Log a user search query"""
    query_text: str = Field(..., min_length=1, max_length=500)
    intent: str | None = None  # AI-detected intent
    user_id: int | None = None
    session_id: str | None = None
    result_count: int = 0
    clicked_product_id: int | None = None
    dwell_time_ms: int | None = None  # How long user spent on results


class LogClickRequest(BaseModel):
    """Log a product click for recommendation training"""
    product_id: int = Field(..., gt=0)
    user_id: int | None = None
    session_id: str | None = None
    query_text: str | None = Field(default=None, max_length=500)


class SearchHistoryResponse(BaseModel):
    """User search history item"""
    id: int
    query_text: str
    intent: str | None
    result_count: int
    created_at: datetime
    clicked_product_id: int | None = None

    class Config:
        from_attributes = True


class SearchQueryAnalytics(BaseModel):
    """Aggregated search query analytics"""
    id: int
    query_text: str
    detected_intent: str | None
    search_count: int
    result_count_avg: float | None
    click_through_rate: float | None
    is_trending: bool
    last_searched_at: datetime | None
    created_at: datetime

    class Config:
        from_attributes = True


class TrendingSearchesResponse(BaseModel):
    """Response for trending searches"""
    trending: list[SearchQueryAnalytics]
    total_count: int


class UserRecentSearchResponse(BaseModel):
    id: int
    query_text: str
    intent: str | None
    search_count: int
    last_result_count: int
    last_searched_at: datetime

    class Config:
        from_attributes = True


class UserRecentClickResponse(BaseModel):
    id: int
    product_id: int
    click_count: int
    last_clicked_at: datetime

    class Config:
        from_attributes = True


class RecommendationItem(BaseModel):
    product_id: int
    title: str
    price: float
    currency: str
    brand: str | None = None
    image_url: str | None = None
    score: float
    reason: str | None = None
    reason_text: str | None = None
    signals: dict[str, float] | None = None


class RecommendationResponse(BaseModel):
    recommendations: list[RecommendationItem]
    total_count: int
    source: str


class CartSignalLogRequest(BaseModel):
    """Cart interaction event used for recommendation personalization."""

    product_id: int = Field(..., gt=0)
    event_type: Literal["add", "remove", "update_qty", "clear"]
    quantity: int = Field(default=1, ge=0)
    user_id: int | None = None
    session_id: str | None = None
    cart_subtotal: float | None = None


class RecentlyViewedItem(BaseModel):
    product_id: int
    title: str
    price: float
    currency: str
    brand: str | None = None
    image_url: str | None = None
    click_count: int
    last_viewed_at: datetime


class RecentlyViewedResponse(BaseModel):
    items: list[RecentlyViewedItem]
    total_count: int
    source: str


class ProductKeywordResponse(BaseModel):
    """Product keywords for search relevance"""
    id: int
    product_id: int
    keyword: str
    priority: int
    source: str
    is_active: bool

    class Config:
        from_attributes = True


class InventoryResponse(BaseModel):
    """Warehouse inventory details"""
    id: int
    product_id: int
    warehouse_id: int
    warehouse_name: str
    stock_qty: int
    reorder_level: int
    location: str | None
    last_counted_at: datetime | None

    class Config:
        from_attributes = True


class AiCollectionJourney(BaseModel):
    prompt: str
    seed: str
    source: Literal["gemini", "fallback"]
    fallback_used: bool
    intent: str
    categories: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    price_hint: Literal["budget", "mid", "premium", "unspecified"] = "unspecified"
    hero_title: str | None = None
    hero_image_url: str | None = None


class AiCollectionCopy(BaseModel):
    title: str
    subtitle: str
    story_intro: str | None = None
    badges: list[str] = Field(default_factory=list)


class AiCollectionProductItem(ProductListItem):
    collection_item_id: int | None = None
    ai_score: float
    ai_reason: str
    ai_reason_short: str
    ai_copy_snippet: str | None = None
    ai_signals: dict[str, float]
    intent_keywords: list[str] = Field(default_factory=list)


class AiCollectionResponse(BaseModel):
    version: str = "v1"
    collection_id: str
    journey: AiCollectionJourney
    copy: AiCollectionCopy
    items: list[AiCollectionProductItem]
    total_count: int
    limit: int


class AiCollectionEventRequest(BaseModel):
    collection_id: str = Field(..., min_length=3, max_length=64)
    product_id: int = Field(..., gt=0)
    event_type: Literal["view", "click", "add_to_cart"]
    collection_item_id: int | None = None
    user_id: int | None = None
    session_id: str | None = None
    context_query: str | None = Field(default=None, max_length=500)


class HomeAnnouncementItem(BaseModel):
    id: str
    title: str
    body: str
    search_query: str
    cta_label: str = "Explore"
    banner_slot: Literal["teal", "coral", "sand", "indigo", "mint", "amber"] = "teal"
    banner_image_url: str | None = None


class HomeAdsResponse(BaseModel):
    version: str = "v1"
    source: Literal["gemini", "fallback"]
    fallback_used: bool = False
    cache_hit: bool = False
    generated_at: int
    announcements: list[HomeAnnouncementItem] = Field(default_factory=list)


class BudgetGameStartRequest(BaseModel):
    user_id: int | None = None
    session_id: str | None = Field(default=None, max_length=100)
    room_type: str = Field(default="living-room", min_length=2, max_length=80)
    target_budget: float = Field(default=40000, ge=1000, le=500000)
    rounds: int = Field(default=3, ge=1, le=5)
    options_per_round: int = Field(default=3, ge=2, le=4)


class BudgetGameOption(BaseModel):
    product_id: int
    title: str
    price: float
    currency: str
    image_url: str | None = None
    category_name: str | None = None


class BudgetGameRound(BaseModel):
    round_number: int
    options: list[BudgetGameOption] = Field(default_factory=list)


class BudgetGameStartResponse(BaseModel):
    game_session_id: str
    room_type: str
    target_budget: float
    currency: str
    rounds_total: int
    options_per_round: int
    rounds: list[BudgetGameRound] = Field(default_factory=list)
    expires_in_sec: int


class BudgetGameSubmitRequest(BaseModel):
    game_session_id: str = Field(..., min_length=8, max_length=120)
    round_number: int = Field(..., ge=1, le=5)
    selected_product_id: int = Field(..., gt=0)


class BudgetGameSubmitResponse(BaseModel):
    game_session_id: str
    round_number: int
    selected_product_id: int
    selected_price: float
    running_total: float
    remaining_budget: float
    rounds_completed: int
    rounds_total: int
    is_complete: bool
    is_within_budget: bool


class BudgetGameCompleteRequest(BaseModel):
    game_session_id: str = Field(..., min_length=8, max_length=120)


class BudgetGameReward(BaseModel):
    reward_type: str = "coupon"
    reward_value: str
    coupon_code: str | None = None
    expires_in_hours: int = 24


class BudgetGameCompleteResponse(BaseModel):
    game_session_id: str
    is_complete: bool
    final_total: float
    target_budget: float
    is_within_budget: bool
    score: int
    reward: BudgetGameReward | None = None
