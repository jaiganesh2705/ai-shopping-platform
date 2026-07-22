from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class Category(Base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True, index=True)
    parent_id = Column(Integer, ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True)
    name = Column(String(150), nullable=False)
    slug = Column(String(150), unique=True, nullable=False, index=True)
    is_active = Column(Boolean, default=True, nullable=False)
    sort_order = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    category_id = Column(Integer, ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True)
    sku = Column(String(64), unique=True, nullable=False, index=True)
    title = Column(String(255), nullable=False, index=True)
    short_description = Column(String(500), nullable=True)
    description = Column(Text, nullable=True)
    brand = Column(String(120), nullable=True, index=True)
    currency = Column(String(10), nullable=False, default="INR")
    price = Column(Numeric(12, 2), nullable=False)
    compare_at_price = Column(Numeric(12, 2), nullable=True)
    stock_qty = Column(Integer, nullable=False, default=0)
    is_active = Column(Boolean, default=True, nullable=False)
    is_featured = Column(Boolean, default=False, nullable=False)
    rating_avg = Column(Numeric(3, 2), nullable=False, default=0)
    rating_count = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    category = relationship("Category")


class ProductImage(Base):
    __tablename__ = "product_images"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    image_url = Column(String(1024), nullable=False)
    alt_text = Column(String(255), nullable=True)
    is_primary = Column(Boolean, default=False, nullable=False)
    display_order = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    product = relationship("Product")


class ProductAttribute(Base):
    __tablename__ = "product_attributes"
    __table_args__ = (
        UniqueConstraint("product_id", "attr_key", "attr_value", name="uq_product_attribute_value"),
    )

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    attr_key = Column(String(100), nullable=False, index=True)
    attr_value = Column(String(255), nullable=False, index=True)
    attr_group = Column(String(100), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    product = relationship("Product")


class RelatedProduct(Base):
    __tablename__ = "related_products"
    __table_args__ = (
        UniqueConstraint("product_id", "related_product_id", "relation_type", name="uq_related_products"),
    )

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    related_product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    relation_type = Column(String(30), nullable=False, default="similar", index=True)
    score = Column(Numeric(5, 4), nullable=False, default=0)
    source = Column(String(30), nullable=False, default="rules")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class ProductReview(Base):
    __tablename__ = "product_reviews"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, nullable=True, index=True)
    rating = Column(Integer, nullable=False)
    title = Column(String(150), nullable=True)
    review_text = Column(Text, nullable=True)
    is_verified_purchase = Column(Boolean, default=False, nullable=False)
    is_approved = Column(Boolean, default=True, nullable=False)
    helpful_count = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    product = relationship("Product")


class ProductSynonym(Base):
    __tablename__ = "product_synonyms"
    __table_args__ = (
        UniqueConstraint("normalized_term", "synonym", "language_code", name="uq_product_synonym_lang"),
    )

    id = Column(Integer, primary_key=True, index=True)
    term = Column(String(150), nullable=False, index=True)
    normalized_term = Column(String(150), nullable=False, index=True)
    synonym = Column(String(150), nullable=False, index=True)
    language_code = Column(String(10), nullable=False, default="en", index=True)
    priority = Column(Integer, nullable=False, default=100)
    context = Column(String(100), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class ProductKeyword(Base):
    """Curated keywords for each product to improve AI-powered search"""
    __tablename__ = "product_keywords"
    __table_args__ = (
        UniqueConstraint("product_id", "keyword", name="uq_product_keyword"),
    )

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    keyword = Column(String(100), nullable=False, index=True)
    priority = Column(Integer, nullable=False, default=100)  # Higher = more important
    source = Column(String(50), nullable=False, default="manual")  # "ai", "manual", "extracted"
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    product = relationship("Product")


class Inventory(Base):
    """Warehouse-level inventory tracking for multi-location stock management"""
    __tablename__ = "inventory"
    __table_args__ = (
        UniqueConstraint("product_id", "warehouse_id", name="uq_product_warehouse"),
    )

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    warehouse_id = Column(Integer, nullable=False)
    warehouse_name = Column(String(150), nullable=False)  # e.g., "Mumbai Central", "Bangalore South"
    stock_qty = Column(Integer, nullable=False, default=0)
    reorder_level = Column(Integer, nullable=False, default=10)
    location = Column(String(200), nullable=True)  # Shelf/rack location within warehouse
    last_counted_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    product = relationship("Product")


class UserSearchHistory(Base):
    """User search queries for personalization and analytics"""
    __tablename__ = "user_search_history"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=True, index=True)  # NULL for anonymous users
    query_text = Column(String(500), nullable=False, index=True)
    intent = Column(String(50), nullable=True)  # "move_out", "wfh_setup", etc.
    result_count = Column(Integer, nullable=False, default=0)
    clicked_product_id = Column(Integer, ForeignKey("products.id", ondelete="SET NULL"), nullable=True)
    dwell_time_ms = Column(Integer, nullable=True)  # How long user stayed on results page
    session_id = Column(String(100), nullable=True)  # Track user session
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

    product = relationship("Product")


class SearchQuery(Base):
    """Aggregated search analytics for trending searches and insights"""
    __tablename__ = "search_queries"

    id = Column(Integer, primary_key=True, index=True)
    query_text = Column(String(500), nullable=False, unique=True, index=True)
    detected_intent = Column(String(50), nullable=True)  # What AI detected
    search_count = Column(Integer, nullable=False, default=1)  # Total times searched
    result_count_avg = Column(Numeric(5, 1), nullable=True)  # Average results returned
    click_through_rate = Column(Numeric(4, 2), nullable=True)  # CTR %
    conversion_rate = Column(Numeric(4, 2), nullable=True)  # Conversion %
    top_clicked_product_id = Column(Integer, ForeignKey("products.id", ondelete="SET NULL"), nullable=True)
    is_trending = Column(Boolean, default=False, nullable=False)  # Popular recently
    last_searched_at = Column(DateTime(timezone=True), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    product = relationship("Product")


class UserRecentSearch(Base):
    """Collapsed recent-search view for fast personalization lookups"""
    __tablename__ = "user_recent_searches"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=True, index=True)
    session_id = Column(String(100), nullable=True, index=True)
    query_text = Column(String(500), nullable=False, index=True)
    intent = Column(String(50), nullable=True)
    search_count = Column(Integer, nullable=False, default=1)
    last_result_count = Column(Integer, nullable=False, default=0)
    last_searched_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class UserRecentClick(Base):
    """Collapsed recent click interactions for recommendation seeding"""
    __tablename__ = "user_recent_clicks"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=True, index=True)
    session_id = Column(String(100), nullable=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    click_count = Column(Integer, nullable=False, default=1)
    last_clicked_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    product = relationship("Product")


class ProductCooccurrence(Base):
    """Pairwise product cooccurrence counts used for collaborative filtering"""
    __tablename__ = "product_cooccurrence"
    __table_args__ = (
        UniqueConstraint("product_a_id", "product_b_id", name="uq_product_cooccurrence_pair"),
        CheckConstraint("product_a_id < product_b_id", name="ck_product_cooccurrence_order"),
    )

    id = Column(Integer, primary_key=True, index=True)
    product_a_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    product_b_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    cooccurrence_count = Column(Integer, nullable=False, default=1)
    score = Column(Numeric(8, 4), nullable=False, default=0)
    last_updated_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class CartSignal(Base):
    """Raw cart interaction events used to improve recommendation quality."""

    __tablename__ = "cart_signals"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=True, index=True)
    session_id = Column(String(100), nullable=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type = Column(String(30), nullable=False, index=True)
    quantity = Column(Integer, nullable=False, default=1)
    cart_subtotal = Column(Numeric(12, 2), nullable=True)
    signal_strength = Column(Numeric(8, 4), nullable=False, default=1)
    occurred_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    product = relationship("Product")


class AiCollection(Base):
    """Persisted AI collection journey to enable reproducible shared URLs."""

    __tablename__ = "ai_collections"

    id = Column(Integer, primary_key=True, index=True)
    collection_id = Column(String(64), unique=True, nullable=False, index=True)
    prompt = Column(Text, nullable=False)
    seed = Column(String(120), nullable=False, index=True)
    hero_title = Column(String(255), nullable=True)
    hero_image_url = Column(String(1024), nullable=True)
    intent = Column(String(80), nullable=False, default="general_search")
    categories_json = Column(Text, nullable=False, default="[]")
    keywords_json = Column(Text, nullable=False, default="[]")
    price_hint = Column(String(30), nullable=False, default="unspecified")
    source = Column(String(40), nullable=False, default="fallback")
    fallback_used = Column(Boolean, nullable=False, default=False)
    section_title = Column(String(255), nullable=False, default="AI Curated Collection")
    section_subtitle = Column(String(600), nullable=False, default="Personalized for your prompt")
    story_intro = Column(Text, nullable=True)
    badges_json = Column(Text, nullable=False, default="[]")
    ranking_weights_json = Column(Text, nullable=False, default="{}")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class AiCollectionItem(Base):
    """Snapshot of product ranking and AI explanations for a collection."""

    __tablename__ = "ai_collection_items"
    __table_args__ = (
        UniqueConstraint("collection_id", "rank_position", name="uq_ai_collection_item_rank"),
    )

    id = Column(Integer, primary_key=True, index=True)
    collection_id = Column(Integer, ForeignKey("ai_collections.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    rank_position = Column(Integer, nullable=False)
    ai_score = Column(Numeric(10, 6), nullable=False, default=0)
    ai_reason = Column(Text, nullable=False)
    ai_reason_short = Column(String(255), nullable=False)
    ai_signals_json = Column(Text, nullable=False, default="{}")
    intent_keywords_json = Column(Text, nullable=False, default="[]")
    ai_copy_snippet = Column(String(400), nullable=True)
    snapshot_title = Column(String(255), nullable=False)
    snapshot_brand = Column(String(120), nullable=True)
    snapshot_currency = Column(String(10), nullable=False, default="INR")
    snapshot_price = Column(Numeric(12, 2), nullable=False)
    snapshot_category_name = Column(String(150), nullable=True)
    snapshot_category_slug = Column(String(150), nullable=True)
    snapshot_image_url = Column(String(1024), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    product = relationship("Product")


class AiCollectionEvent(Base):
    """Behavior feedback from AI collections (view/click/add-to-cart)."""

    __tablename__ = "ai_collection_events"

    id = Column(Integer, primary_key=True, index=True)
    collection_id = Column(Integer, ForeignKey("ai_collections.id", ondelete="CASCADE"), nullable=False, index=True)
    collection_item_id = Column(Integer, ForeignKey("ai_collection_items.id", ondelete="SET NULL"), nullable=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type = Column(String(30), nullable=False, index=True)
    user_id = Column(Integer, nullable=True, index=True)
    session_id = Column(String(100), nullable=True, index=True)
    signal_weight = Column(Numeric(8, 4), nullable=False, default=1)
    context_query = Column(String(500), nullable=True)
    occurred_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class AiRankingWeight(Base):
    """Adaptive blend weights for AI collection ranking signals."""

    __tablename__ = "ai_ranking_weights"

    id = Column(Integer, primary_key=True, index=True)
    profile_name = Column(String(50), unique=True, nullable=False, default="default")
    intent_weight = Column(Numeric(8, 4), nullable=False, default=0.42)
    lexical_weight = Column(Numeric(8, 4), nullable=False, default=0.24)
    embedding_weight = Column(Numeric(8, 4), nullable=False, default=0.22)
    price_weight = Column(Numeric(8, 4), nullable=False, default=0.12)
    learning_rate = Column(Numeric(8, 4), nullable=False, default=0.03)
    click_events = Column(Integer, nullable=False, default=0)
    add_to_cart_events = Column(Integer, nullable=False, default=0)
    updated_from_feedback = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class AiUsageLog(Base):
    """Per-call log of AI service usage for cost tracking dashboards."""

    __tablename__ = "ai_usage_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=True, index=True)
    session_id = Column(String(100), nullable=True, index=True)
    feature = Column(String(60), nullable=False, index=True)
    model_name = Column(String(80), nullable=False, default="gemini-1.5-flash")
    source = Column(String(20), nullable=False, default="gemini")
    fallback_used = Column(Boolean, nullable=False, default=False)
    request_size = Column(Integer, nullable=False, default=0)
    response_size = Column(Integer, nullable=False, default=0)
    input_tokens = Column(Integer, nullable=False, default=0)
    output_tokens = Column(Integer, nullable=False, default=0)
    latency_ms = Column(Numeric(10, 2), nullable=False, default=0)
    estimated_cost_usd = Column(Numeric(12, 6), nullable=False, default=0)
    request_hash = Column(String(64), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)