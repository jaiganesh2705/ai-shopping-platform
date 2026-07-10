"""
Product Search Routes v1
Advanced search with synonym expansion, filters, and autocomplete
"""

import logging
import time

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from typing import Optional

from app.ai_intent import extract_search_intent, generate_theme_palette, generate_mascot_sticker
from app.database import get_db
from app.gcs_image_urls import resolve_image_url
from app.models import ProductImage
from app.schemas import AiIntentRequest, AiIntentResponse, GenerateThemeRequest, GenerateThemeResponse, GenerateMascotRequest, GenerateMascotResponse, ProductListItem, ProductListResponse
from app.search import (
    get_available_filters,
    get_search_suggestions,
    get_synonym_variations,
    search_products,
    search_products_with_intent,
)

router = APIRouter(prefix="/api/v1/search", tags=["Search v1"])
logger = logging.getLogger("product-service.search")


def _get_primary_images_by_product(db: Session, product_ids: list[int]) -> dict[int, str]:
    """Helper to get primary images for products"""
    if not product_ids:
        return {}

    primary_images = (
        db.query(ProductImage)
        .filter(ProductImage.product_id.in_(product_ids), ProductImage.is_primary.is_(True))
        .order_by(ProductImage.product_id.asc(), ProductImage.display_order.asc(), ProductImage.id.asc())
        .all()
    )

    image_map: dict[int, str] = {}
    for image in primary_images:
        if image.product_id not in image_map:
            image_map[image.product_id] = resolve_image_url(image.image_url)

    # Fallback: if no primary image, get any image
    missing = [pid for pid in product_ids if pid not in image_map]
    if missing:
        fallback_images = (
            db.query(ProductImage)
            .filter(ProductImage.product_id.in_(missing))
            .order_by(ProductImage.product_id.asc(), ProductImage.display_order.asc(), ProductImage.id.asc())
            .all()
        )
        for image in fallback_images:
            if image.product_id not in image_map:
                image_map[image.product_id] = resolve_image_url(image.image_url)

    return image_map


@router.get("/products", response_model=ProductListResponse)
def search_products_endpoint(
    q: Optional[str] = Query(default=None, description="Search query (product name, brand, description)"),
    category_id: Optional[int] = Query(default=None, description="Filter by category ID"),
    brand: Optional[str] = Query(default=None, description="Filter by brand name"),
    attr_key: Optional[str] = Query(default=None, description="Filter by attribute key (e.g., 'color')"),
    attr_value: Optional[str] = Query(default=None, description="Filter by attribute value (e.g., 'red')"),
    min_price: Optional[float] = Query(default=None, description="Minimum price filter"),
    max_price: Optional[float] = Query(default=None, description="Maximum price filter"),
    in_stock: bool = Query(default=False, description="Only show in-stock products"),
    sort_by: str = Query(
        default="relevance",
        description="Sort order: relevance, price_asc, price_desc, newest, rating",
    ),
    limit: int = Query(default=20, ge=1, le=100, description="Results per page"),
    offset: int = Query(default=0, ge=0, description="Pagination offset"),
    db: Session = Depends(get_db),
):
    """
    Advanced product search with synonym expansion and filters
    
    **Features:**
    - Full-text search with synonym expansion
    - Multiple filter options (category, brand, price, attributes, stock)
    - Multiple sort options (relevance, price, newest, rating)
    - Pagination support
    
    **Examples:**
    
    1. Simple search:
       GET /api/v1/search/products?q=chair
    
    2. Search with filters:
       GET /api/v1/search/products?q=sofa&category_id=5&min_price=1000&max_price=5000
    
    3. Search by attribute:
       GET /api/v1/search/products?q=furniture&attr_key=color&attr_value=brown
    
    4. Brand and price filter:
       GET /api/v1/search/products?brand=IKEA&min_price=500&max_price=2000&sort_by=price_asc
    
    5. In-stock only:
       GET /api/v1/search/products?q=bed&in_stock=true&sort_by=rating
    """
    
    # Perform intent-aware retrieval for long natural-language queries.
    use_intent_aware_search = bool(q and len(q.split()) >= 4 and sort_by == "relevance")
    if use_intent_aware_search:
        intent_payload, source, fallback_used = extract_search_intent(q)
        logger.info(
            "search_products intent_path source=%s fallback=%s intent=%s q=%s",
            source,
            fallback_used,
            intent_payload.get("intent"),
            q[:180],
        )
        products, total_count = search_products_with_intent(
            db,
            original_query=q,
            intent_payload=intent_payload,
            category_id=category_id,
            brand=brand,
            attr_key=attr_key,
            attr_value=attr_value,
            min_price=min_price,
            max_price=max_price,
            in_stock_only=in_stock,
            limit=limit,
            offset=offset,
            sort_by=sort_by,
        )
    else:
        products, total_count = search_products(
            db,
            search_term=q,
            category_id=category_id,
            brand=brand,
            attr_key=attr_key,
            attr_value=attr_value,
            min_price=min_price,
            max_price=max_price,
            in_stock_only=in_stock,
            limit=limit,
            offset=offset,
            sort_by=sort_by,
        )
    
    # Get images
    product_ids = [p.id for p in products]
    image_map = _get_primary_images_by_product(db, product_ids)
    
    # Build response items
    items = [
        ProductListItem(
            id=product.id,
            sku=product.sku,
            title=product.title,
            short_description=product.short_description,
            brand=product.brand,
            currency=product.currency,
            price=float(product.price),
            compare_at_price=float(product.compare_at_price) if product.compare_at_price else None,
            rating_avg=float(product.rating_avg),
            rating_count=product.rating_count,
            stock_qty=product.stock_qty,
            is_featured=product.is_featured,
            category_name=product.category.name if product.category else None,
            category_slug=product.category.slug if product.category else None,
            primary_image_url=image_map.get(product.id),
        )
        for product in products
    ]
    
    return ProductListResponse(
        items=items,
        total_count=total_count,
        limit=limit,
        offset=offset,
        has_next=(offset + limit) < total_count,
        selected_category_slug=None,
    )


@router.get("/suggestions", response_model=dict)
def get_autocomplete_suggestions(
    q: str = Query(..., min_length=2, description="Partial search term for autocomplete"),
    limit: int = Query(default=10, ge=1, le=50, description="Max suggestions"),
    db: Session = Depends(get_db),
):
    """
    Get autocomplete suggestions for search queries
    
    **Features:**
    - Suggests product titles
    - Suggests brand names
    - Suggests synonyms
    - Case-insensitive matching
    
    **Example:**
    GET /api/v1/search/suggestions?q=chai&limit=10
    """
    suggestions = get_search_suggestions(db, q, limit=limit)
    
    return {
        "query": q,
        "suggestions": suggestions,
        "count": len(suggestions),
    }


@router.get("/synonyms", response_model=dict)
def get_search_term_synonyms(
    term: str = Query(..., description="Search term to get synonyms for"),
    language: str = Query(default="en", description="Language code (en, ja, etc.)"),
    db: Session = Depends(get_db),
):
    """
    Get all synonym variations for a search term
    
    Useful for understanding how the search will be expanded
    
    **Examples:**
    
    1. English synonyms:
       GET /api/v1/search/synonyms?term=sofa&language=en
    
    2. Japanese synonyms:
       GET /api/v1/search/synonyms?term=chair&language=ja
    """
    variations = get_synonym_variations(db, term, language_code=language)
    
    return {
        "original_term": term,
        "normalized_term": variations[0] if variations else term,
        "all_terms": variations,
        "synonym_count": len(variations) - 1,  # Exclude original term
        "language": language,
    }


@router.get("/filters", response_model=dict)
def get_available_search_filters(
    q: Optional[str] = Query(default=None, description="Current search query (optional)"),
    category_id: Optional[int] = Query(default=None, description="Current category filter (optional)"),
    db: Session = Depends(get_db),
):
    """
    Get available filter options for the current search context
    
    Useful for building faceted search UI with available options
    
    **Returns:**
    - Available brands
    - Price range (min/max)
    
    **Examples:**
    
    1. Get all available filters:
       GET /api/v1/search/filters
    
    2. Get filters for current search:
       GET /api/v1/search/filters?q=furniture&category_id=5
    """
    filters = get_available_filters(db, search_term=q, category_id=category_id)
    
    return {
        "brands": filters["brands"],
        "price_range": filters["price_range"],
        "query_context": {
            "search_term": q,
            "category_id": category_id,
        },
    }


@router.post("/intent", response_model=AiIntentResponse)
def extract_search_intent_endpoint(payload: AiIntentRequest):
    """
    Convert natural language shopping query into a normalized intent payload.

    This endpoint uses Vertex Gemini when available and falls back to deterministic
    local parsing if AI is unavailable or returns invalid output.
    """
    started = time.perf_counter()
    normalized_payload, source, fallback_used = extract_search_intent(payload.query)
    latency_ms = (time.perf_counter() - started) * 1000

    logger.info(
        "intent_query source=%s fallback=%s latency_ms=%.2f intent=%s query=%s",
        source,
        fallback_used,
        latency_ms,
        normalized_payload.get("intent"),
        payload.query[:180],
    )

    return AiIntentResponse(
        query=payload.query,
        payload=normalized_payload,
        source=source,
        fallback_used=fallback_used,
        latency_ms=round(latency_ms, 2),
    )


@router.post("/generate-theme", response_model=GenerateThemeResponse)
def generate_theme_endpoint(payload: GenerateThemeRequest):
    """
    Generate a full UI color palette from any theme description using Vertex AI Gemini.

    The returned `vars` dict maps directly to CSS custom property names used by the
    frontend theme system and can be applied instantly without a page reload.

    Example input: {"description": "FIFA World Cup"}
    """
    started = time.perf_counter()
    theme_name, css_vars, source, fallback_used = generate_theme_palette(payload.description)
    latency_ms = (time.perf_counter() - started) * 1000

    logger.info(
        "generate_theme source=%s fallback=%s latency_ms=%.2f description=%s",
        source,
        fallback_used,
        latency_ms,
        payload.description[:80],
    )

    return GenerateThemeResponse(
        theme_name=theme_name or payload.description,
        palette=css_vars,
        source=source,
        fallback_used=fallback_used,
    )


@router.post("/generate-mascot", response_model=GenerateMascotResponse)
def generate_mascot_endpoint(payload: GenerateMascotRequest):
    """
    Generate a fun SVG mascot sticker for any search query using Vertex AI Gemini.
    Returns character name, emoji, tagline, accent color, and a complete SVG drawing.
    """
    started = time.perf_counter()
    character_name, emoji, tagline, accent_color, svg_code, source, fallback_used = generate_mascot_sticker(payload.query)
    latency_ms = (time.perf_counter() - started) * 1000

    logger.info(
        "generate_mascot source=%s fallback=%s latency_ms=%.2f query=%s",
        source, fallback_used, latency_ms, payload.query[:80],
    )

    return GenerateMascotResponse(
        character_name=character_name,
        emoji=emoji,
        tagline=tagline,
        accent_color=accent_color,
        svg_code=svg_code,
        source=source,
        fallback_used=fallback_used,
    )
