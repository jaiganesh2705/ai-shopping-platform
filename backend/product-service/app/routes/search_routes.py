"""
Product Search Routes v1
Advanced search with synonym expansion, filters, and autocomplete
"""

import logging
import os
import re
import threading
import time
import json
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, Query, HTTPException
from sqlalchemy.orm import Session
from typing import Any, Optional

from app.ai_intent import extract_search_intent, generate_theme_palette, generate_mascot_sticker
from app.ai_chat import run_concierge_turn
from app.ai_rerank import compute_prompt_product_embedding_similarities, generate_collection_storytelling
from app.ai_usage import log_ai_usage
from app.database import SessionLocal, get_db
from app.gcs_image_urls import resolve_image_url
from app.intent_category_map import resolve_intent_to_categories
from app.models import ProductImage, AiCollection, AiCollectionItem, AiRankingWeight
from app.schemas import (
    AiIntentRequest, AiIntentResponse,
    AiChatRequest, AiChatResponse, AiChatChip, AiChatProduct,
    GenerateThemeRequest, GenerateThemeResponse,
    GenerateMascotRequest, GenerateMascotResponse,
    ProductListItem, ProductListResponse,
)
from app.search import (
    get_available_filters,
    get_search_suggestions,
    rerank_products_with_ai_signals,
    get_synonym_variations,
    search_products,
    search_products_with_intent,
)
from app.schemas import AiCollectionResponse, AiCollectionProductItem, AiCollectionJourney, AiCollectionCopy

router = APIRouter(prefix="/api/v1/search", tags=["Search v1"])
logger = logging.getLogger("product-service.search")


def _safe_log_ai_usage_bg(
    *,
    feature: str,
    request_text: str,
    response_text: str,
    source: str,
    fallback_used: bool,
    latency_ms: float,
) -> None:
    """Background task helper: opens its own DB session and logs AI usage.

    Runs AFTER the HTTP response is sent so it can never contribute to a 504
    Gateway Timeout on the AI endpoint. All exceptions are swallowed.
    """
    db = SessionLocal()
    try:
        log_ai_usage(
            db,
            feature=feature,
            request_text=request_text,
            response_text=response_text,
            source=source,
            fallback_used=fallback_used,
            latency_ms=latency_ms,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("bg_ai_usage_log_failed feature=%s error=%s", feature, exc)
    finally:
        try:
            db.close()
        except Exception:  # noqa: BLE001
            pass


def _build_collection_copy(prompt: str, hero_title: Optional[str], intent_payload: dict) -> AiCollectionCopy:
    intent_name = str(intent_payload.get("intent") or "general_search").replace("_", " ").strip()
    keywords = [k for k in (intent_payload.get("keywords") or []) if isinstance(k, str) and k.strip()]
    price_hint = str(intent_payload.get("price_hint") or "unspecified").strip().lower()

    title = hero_title.strip() if hero_title and hero_title.strip() else "AI Curated Collection"
    subtitle = f"Built for '{prompt}' using intent: {intent_name or 'general search'}"

    badges = ["AI Curated", "Intent Aware", "Re-ranked"]
    if keywords:
        badges.extend([f"{kw.title()} Focus" for kw in keywords[:2]])
    if price_hint != "unspecified":
        badges.append(f"{price_hint.title()} Tone")

    # Keep a concise set for the frontend hero badge row.
    unique_badges: list[str] = []
    seen: set[str] = set()
    for badge in badges:
        if badge in seen:
            continue
        seen.add(badge)
        unique_badges.append(badge)
        if len(unique_badges) >= 6:
            break

    return AiCollectionCopy(title=title, subtitle=subtitle, story_intro=None, badges=unique_badges)


def _load_ranking_weights(db: Session) -> dict[str, float]:
    row = db.query(AiRankingWeight).filter(AiRankingWeight.profile_name == "default").first()
    if not row:
        row = AiRankingWeight(
            profile_name="default",
            intent_weight=0.42,
            lexical_weight=0.24,
            embedding_weight=0.22,
            price_weight=0.12,
            learning_rate=0.03,
        )
        db.add(row)
        db.flush()

    return {
        "intent": float(row.intent_weight or 0.42),
        "lexical": float(row.lexical_weight or 0.24),
        "embedding": float(row.embedding_weight or 0.22),
        "price": float(row.price_weight or 0.12),
    }


def _build_ai_collection_response_from_db(collection: AiCollection, items: list[AiCollectionItem]) -> AiCollectionResponse:
    response_items = [
        AiCollectionProductItem(
            id=item.product_id,
            sku="",
            title=item.snapshot_title,
            short_description=None,
            brand=item.snapshot_brand,
            currency=item.snapshot_currency,
            price=float(item.snapshot_price),
            compare_at_price=None,
            rating_avg=0,
            rating_count=0,
            stock_qty=0,
            is_featured=False,
            category_name=item.snapshot_category_name,
            category_slug=item.snapshot_category_slug,
            primary_image_url=item.snapshot_image_url,
            collection_item_id=item.id,
            ai_score=float(item.ai_score),
            ai_reason=item.ai_reason,
            ai_reason_short=item.ai_reason_short,
            ai_copy_snippet=item.ai_copy_snippet,
            ai_signals=json.loads(item.ai_signals_json or "{}"),
            intent_keywords=json.loads(item.intent_keywords_json or "[]"),
        )
        for item in items
    ]

    return AiCollectionResponse(
        collection_id=collection.collection_id,
        journey=AiCollectionJourney(
            prompt=collection.prompt,
            seed=collection.seed,
            source=collection.source,
            fallback_used=collection.fallback_used,
            intent=collection.intent,
            categories=json.loads(collection.categories_json or "[]"),
            keywords=json.loads(collection.keywords_json or "[]"),
            price_hint=collection.price_hint,
            hero_title=collection.hero_title,
            hero_image_url=collection.hero_image_url,
        ),
        copy=AiCollectionCopy(
            title=collection.section_title,
            subtitle=collection.section_subtitle,
            story_intro=collection.story_intro,
            badges=json.loads(collection.badges_json or "[]"),
        ),
        items=response_items,
        total_count=len(response_items),
        limit=len(response_items),
    )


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
    
    # Perform intent-aware retrieval for natural-language queries.
    style_signal_tokens = {"setup", "style", "look", "vibe", "premium", "cozy", "modern", "minimal"}
    flat_tokens = set((q or "").lower().strip().split()) if q else set()
    use_intent_aware_search = bool(
        q
        and sort_by == "relevance"
        and (len((q or "").split()) >= 3 or bool(flat_tokens & style_signal_tokens))
    )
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
        "brands": filters.get("brands", []),
        "price_range": filters.get("price_range", {"min": 0, "max": 100000}),
        "color_tones": filters.get("color_tones", []),
        "styles": filters.get("styles", []),
        "materials": filters.get("materials", []),
        "moods": filters.get("moods", []),
        "stock_status": filters.get("stock_status", {}),
        "ratings": filters.get("ratings", {}),
        "query_context": {
            "search_term": q,
            "category_id": category_id,
        },
    }


@router.post("/intent", response_model=AiIntentResponse)
def extract_search_intent_endpoint(
    payload: AiIntentRequest,
    db: Session = Depends(get_db),
):
    """
    Convert natural language shopping query into a normalized intent payload.

    This endpoint uses Vertex Gemini when available and falls back to deterministic
    local parsing if AI is unavailable or returns invalid output. The response
    also includes ``resolved_categories`` — the actual DB category display names
    the AI's semantic labels were grounded to — so the UI banner can advertise
    the same categories users see on product cards.
    """
    started = time.perf_counter()
    normalized_payload, source, fallback_used = extract_search_intent(payload.query)

    # Ground the semantic labels in the real taxonomy so the banner shows
    # DB categories, not free-form AI tags.
    try:
        _, resolved_names = resolve_intent_to_categories(db, normalized_payload)
        normalized_payload["resolved_categories"] = resolved_names
    except Exception as exc:  # noqa: BLE001
        logger.warning("intent_query resolve_categories failed: %s", exc)
        normalized_payload.setdefault("resolved_categories", [])

    latency_ms = (time.perf_counter() - started) * 1000

    logger.info(
        "intent_query source=%s fallback=%s latency_ms=%.2f intent=%s resolved=%s query=%s",
        source,
        fallback_used,
        latency_ms,
        normalized_payload.get("intent"),
        normalized_payload.get("resolved_categories"),
        payload.query[:180],
    )

    return AiIntentResponse(
        query=payload.query,
        payload=normalized_payload,
        source=source,
        fallback_used=fallback_used,
        latency_ms=round(latency_ms, 2),
    )


@router.post("/ai-chat", response_model=AiChatResponse)
def ai_shopping_concierge(
    payload: AiChatRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """
    Conversational AI shopping concierge.

    Maintains conversation state on the client and invokes Gemini to:
      * Generate a natural-language reply.
      * Suggest quick-reply chips for the next turn.
      * Decide when the intent is concrete enough to search.
      * Extract structured filters (budget, categories, style).

    When ``ready_to_search`` is true the endpoint additionally runs an
    intent-aware product search and attaches the top items to the response
    so the frontend can render them inline in the chat.
    """
    started = time.perf_counter()

    history = [m.model_dump() for m in payload.history]
    context = payload.context or {}

    concierge_payload, source, fallback_used = run_concierge_turn(
        message=payload.message,
        history=history,
        context=context,
    )

    products_out: list[AiChatProduct] = []
    show_products = False

    if concierge_payload.get("search_query"):
        filters = concierge_payload.get("filters") or {}
        try:
            intent_payload, _, _ = extract_search_intent(concierge_payload["search_query"])
            products, _ = search_products_with_intent(
                db,
                original_query=concierge_payload["search_query"],
                intent_payload=intent_payload,
                min_price=filters.get("min_price"),
                max_price=filters.get("max_price"),
                limit=6,
                offset=0,
                sort_by="relevance",
            )

            if not products:
                # Lexical fallback so the chat never dead-ends with zero items.
                products, _ = search_products(
                    db,
                    search_term=concierge_payload["search_query"],
                    min_price=filters.get("min_price"),
                    max_price=filters.get("max_price"),
                    limit=6,
                    offset=0,
                    sort_by="relevance",
                )

            product_ids = [p.id for p in products]
            image_map = _get_primary_images_by_product(db, product_ids)

            keyword_hints = [str(k) for k in (intent_payload.get("keywords") or [])][:3]
            for p in products:
                reason_bits: list[str] = []
                if keyword_hints:
                    reason_bits.append(f"Matches {', '.join(keyword_hints)}")
                if filters.get("max_price"):
                    reason_bits.append(f"within ¥{int(filters['max_price']):,}")
                if p.category and p.category.name:
                    reason_bits.append(f"from {p.category.name}")
                ai_reason = " · ".join(reason_bits) if reason_bits else None

                products_out.append(
                    AiChatProduct(
                        id=p.id,
                        title=p.title,
                        brand=p.brand,
                        currency=p.currency,
                        price=float(p.price),
                        primary_image_url=image_map.get(p.id),
                        category_name=p.category.name if p.category else None,
                        ai_reason=ai_reason,
                    )
                )
            show_products = bool(products_out)
        except Exception as exc:  # noqa: BLE001
            logger.warning("ai_chat product search failed: %s", exc)

    session_id = payload.session_id or f"chat_{uuid.uuid4().hex[:16]}"
    latency_ms = (time.perf_counter() - started) * 1000

    logger.info(
        "ai_chat source=%s fallback=%s intent=%s ready=%s products=%s latency_ms=%.2f msg=%s",
        source,
        fallback_used,
        concierge_payload.get("intent"),
        bool(concierge_payload.get("search_query")),
        len(products_out),
        latency_ms,
        payload.message[:180],
    )

    # Log AI usage in the background so it never delays the response.
    background_tasks.add_task(
        _safe_log_ai_usage_bg,
        feature="ai_chat",
        request_text=payload.message[:2000],
        response_text=json.dumps(concierge_payload, ensure_ascii=False)[:2000],
        source=source,
        fallback_used=fallback_used,
        latency_ms=latency_ms,
    )

    return AiChatResponse(
        session_id=session_id,
        reply=concierge_payload.get("reply") or "",
        chips=[AiChatChip(**c) for c in (concierge_payload.get("chips") or [])],
        products=products_out,
        show_products=show_products,
        intent=concierge_payload.get("intent"),
        detected_filters=concierge_payload.get("filters") or {},
        search_query=concierge_payload.get("search_query"),
        source=source,
        fallback_used=fallback_used,
        latency_ms=round(latency_ms, 2),
    )


@router.get("/ai-collection", response_model=AiCollectionResponse)
def build_ai_collection(
    prompt: str = Query(..., min_length=2, max_length=500, description="User prompt driving AI collection"),
    hero_title: Optional[str] = Query(default=None, description="Selected hero title"),
    hero_image_url: Optional[str] = Query(default=None, description="Selected hero image URL"),
    seed: str = Query(default="default", min_length=1, max_length=120, description="Deterministic journey seed"),
    limit: int = Query(default=20, ge=4, le=48, description="Results per AI collection"),
    db: Session = Depends(get_db),
):
    """
    Build a dynamic AI collection powered by intent extraction and explainable reranking.

    This endpoint is designed to keep collection links reproducible:
    same prompt + seed + hero inputs yield stable ordering.
    """
    started = time.perf_counter()

    intent_payload, source, fallback_used = extract_search_intent(prompt)
    candidate_limit = min(max(limit * 6, 80), 360)
    ranking_weights = _load_ranking_weights(db)

    # Step 1: Retrieve broad candidates with intent-aware recall.
    candidates, total_count = search_products_with_intent(
        db,
        original_query=prompt,
        intent_payload=intent_payload,
        limit=candidate_limit,
        offset=0,
        sort_by="relevance",
    )

    # Step 2: Fallback to lexical search if intent recall is sparse.
    if not candidates:
        candidates, total_count = search_products(
            db,
            search_term=prompt,
            limit=candidate_limit,
            offset=0,
            sort_by="relevance",
        )

    embedding_similarity_by_product = compute_prompt_product_embedding_similarities(prompt=prompt, products=candidates)

    ranked = rerank_products_with_ai_signals(
        products=candidates,
        original_query=prompt,
        intent_payload=intent_payload,
        seed=seed,
        embedding_similarity_by_product=embedding_similarity_by_product,
        ranking_weights=ranking_weights,
    )
    selected = ranked[:limit]

    product_ids = [entry["product"].id for entry in selected]
    image_map = _get_primary_images_by_product(db, product_ids)

    storytelling = generate_collection_storytelling(
        prompt=prompt,
        intent=str(intent_payload.get("intent") or "general_search"),
        hero_title=hero_title,
        products=[
            {
                "title": entry["product"].title,
                "brand": entry["product"].brand,
                "category": entry["product"].category.name if entry["product"].category else None,
            }
            for entry in selected
        ],
    )

    snippet_by_title = {
        str(row.get("title")): str(row.get("snippet"))
        for row in storytelling.get("product_snippets") or []
        if row.get("title") and row.get("snippet")
    }

    section_title = str(storytelling.get("section_title") or (hero_title or "AI Curated Collection"))
    section_subtitle = str(storytelling.get("section_subtitle") or f"Built for '{prompt}'")
    story_intro = str(storytelling.get("story_intro") or "")
    badges = [str(b) for b in (storytelling.get("badges") or []) if str(b).strip()][:6]
    if not badges:
        badges = _build_collection_copy(prompt, hero_title, intent_payload).badges

    collection_public_id = f"ai_{uuid.uuid4().hex[:16]}"
    collection_row = AiCollection(
        collection_id=collection_public_id,
        prompt=prompt,
        seed=seed,
        hero_title=hero_title,
        hero_image_url=hero_image_url,
        intent=str(intent_payload.get("intent") or "general_search"),
        categories_json=json.dumps([c for c in (intent_payload.get("categories") or []) if isinstance(c, str)]),
        keywords_json=json.dumps([k for k in (intent_payload.get("keywords") or []) if isinstance(k, str)]),
        price_hint=str(intent_payload.get("price_hint") or "unspecified"),
        source=source,
        fallback_used=fallback_used,
        section_title=section_title,
        section_subtitle=section_subtitle,
        story_intro=story_intro,
        badges_json=json.dumps(badges),
        ranking_weights_json=json.dumps(ranking_weights),
    )
    db.add(collection_row)
    db.flush()

    items: list[AiCollectionProductItem] = []
    for entry in selected:
        product = entry["product"]
        ai_copy_snippet = snippet_by_title.get(product.title)

        item_row = AiCollectionItem(
            collection_id=collection_row.id,
            product_id=product.id,
            rank_position=len(items) + 1,
            ai_score=entry["score"],
            ai_reason=entry["reason_text"],
            ai_reason_short=entry["reason_short"],
            ai_signals_json=json.dumps(entry["signals"]),
            intent_keywords_json=json.dumps(entry["intent_keywords"]),
            ai_copy_snippet=ai_copy_snippet,
            snapshot_title=product.title,
            snapshot_brand=product.brand,
            snapshot_currency=product.currency,
            snapshot_price=float(product.price),
            snapshot_category_name=product.category.name if product.category else None,
            snapshot_category_slug=product.category.slug if product.category else None,
            snapshot_image_url=image_map.get(product.id),
        )
        db.add(item_row)
        db.flush()

        items.append(
            AiCollectionProductItem(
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
                collection_item_id=item_row.id,
                ai_score=entry["score"],
                ai_reason=entry["reason_text"],
                ai_reason_short=entry["reason_short"],
                ai_copy_snippet=ai_copy_snippet,
                ai_signals=entry["signals"],
                intent_keywords=entry["intent_keywords"],
            )
        )

    db.commit()

    latency_ms = (time.perf_counter() - started) * 1000
    logger.info(
        "ai_collection source=%s fallback=%s total=%s selected=%s latency_ms=%.2f prompt=%s",
        source,
        fallback_used,
        total_count,
        len(items),
        latency_ms,
        prompt[:160],
    )

    return AiCollectionResponse(
        collection_id=collection_public_id,
        journey=AiCollectionJourney(
            prompt=prompt,
            seed=seed,
            source=source,
            fallback_used=fallback_used,
            intent=str(intent_payload.get("intent") or "general_search"),
            categories=[c for c in (intent_payload.get("categories") or []) if isinstance(c, str)],
            keywords=[k for k in (intent_payload.get("keywords") or []) if isinstance(k, str)],
            price_hint=str(intent_payload.get("price_hint") or "unspecified"),
            hero_title=hero_title,
            hero_image_url=hero_image_url,
        ),
        copy=AiCollectionCopy(
            title=section_title,
            subtitle=section_subtitle,
            story_intro=story_intro,
            badges=badges,
        ),
        items=items,
        total_count=total_count,
        limit=limit,
    )


@router.get("/ai-collection/{collection_id}", response_model=AiCollectionResponse)
def get_saved_ai_collection(
    collection_id: str,
    db: Session = Depends(get_db),
):
    """Load a previously generated AI collection exactly as persisted."""
    collection = db.query(AiCollection).filter(AiCollection.collection_id == collection_id).first()
    if not collection:
        raise HTTPException(status_code=404, detail="AI collection not found")

    items = (
        db.query(AiCollectionItem)
        .filter(AiCollectionItem.collection_id == collection.id)
        .order_by(AiCollectionItem.rank_position.asc())
        .all()
    )
    return _build_ai_collection_response_from_db(collection, items)


@router.post("/generate-theme", response_model=GenerateThemeResponse)
def generate_theme_endpoint(payload: GenerateThemeRequest, background_tasks: BackgroundTasks):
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

    # Log usage in background so it never blocks the response (prevents 504 timeouts)
    background_tasks.add_task(
        _safe_log_ai_usage_bg,
        feature="generate_theme",
        request_text=payload.description,
        response_text=json.dumps({"theme_name": theme_name, "palette": css_vars}),
        source=source,
        fallback_used=fallback_used,
        latency_ms=latency_ms,
    )

    return GenerateThemeResponse(
        theme_name=theme_name or payload.description,
        palette=css_vars,
        source=source,
        fallback_used=fallback_used,
    )


# ============================================================================
# AI Mascot cache (Redis-backed, in-process fallback, single-flight)
# ----------------------------------------------------------------------------
# Production-grade caching so the mascot sticker feels like a real e-commerce
# feature: deterministic per query, instant on repeat searches (even across
# users), and never re-hits Gemini for the same normalized query while a call
# is already in flight.
# ============================================================================

_MASCOT_REDIS_CLIENT: Any = None
_MASCOT_REDIS_INIT = False
_MASCOT_MEM_CACHE: dict[str, dict[str, Any]] = {}
_MASCOT_MEM_LOCK = threading.Lock()
_MASCOT_MEM_MAX_KEYS = 1000
_MASCOT_INFLIGHT_LOCKS: dict[str, threading.Lock] = {}
_MASCOT_INFLIGHT_REGISTRY_LOCK = threading.Lock()


def _normalize_mascot_key(query: str) -> str:
    """Collapse whitespace, lowercase, strip — so 'Chair', ' chair ', and
    'chair' all share the same cached mascot."""
    return re.sub(r"\s+", " ", (query or "").strip().lower())[:200]


def _mascot_ttl_success() -> int:
    raw = os.getenv("MASCOT_CACHE_TTL_SEC", "604800").strip()  # 7 days default
    try:
        return max(60, int(raw))
    except ValueError:
        return 604800


def _mascot_ttl_fallback() -> int:
    raw = os.getenv("MASCOT_CACHE_TTL_FALLBACK_SEC", "60").strip()  # 1 min default
    try:
        return max(10, int(raw))
    except ValueError:
        return 60


def _get_mascot_redis():
    global _MASCOT_REDIS_CLIENT, _MASCOT_REDIS_INIT
    if _MASCOT_REDIS_INIT:
        return _MASCOT_REDIS_CLIENT

    _MASCOT_REDIS_INIT = True
    redis_url = os.getenv("REDIS_URL", "").strip()
    if not redis_url:
        return None

    try:
        import redis  # type: ignore
        client = redis.Redis.from_url(redis_url, decode_responses=True, socket_timeout=1.5)
        client.ping()
        _MASCOT_REDIS_CLIENT = client
        logger.info("mascot cache backend initialized: redis")
    except Exception as exc:  # noqa: BLE001
        logger.warning("Redis unavailable for mascot cache, using in-memory: %s", exc)
        _MASCOT_REDIS_CLIENT = None
    return _MASCOT_REDIS_CLIENT


def _mascot_redis_key(normalized: str) -> str:
    return f"mascot:v1:{normalized}"


def _read_mascot_cache(normalized: str) -> Optional[dict[str, Any]]:
    if not normalized:
        return None

    client = _get_mascot_redis()
    if client is not None:
        try:
            raw = client.get(_mascot_redis_key(normalized))
            if raw:
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    return parsed
        except Exception as exc:  # noqa: BLE001
            logger.warning("mascot redis read failed: %s", exc)

    now = time.time()
    with _MASCOT_MEM_LOCK:
        row = _MASCOT_MEM_CACHE.get(normalized)
        if not row:
            return None
        if row["expires_at"] <= now:
            _MASCOT_MEM_CACHE.pop(normalized, None)
            return None
        return row["payload"]


def _write_mascot_cache(normalized: str, payload: dict[str, Any], ttl_seconds: int) -> None:
    if not normalized:
        return

    client = _get_mascot_redis()
    if client is not None:
        try:
            client.setex(_mascot_redis_key(normalized), ttl_seconds, json.dumps(payload))
            return
        except Exception as exc:  # noqa: BLE001
            logger.warning("mascot redis write failed, falling back to memory: %s", exc)

    now = time.time()
    with _MASCOT_MEM_LOCK:
        if len(_MASCOT_MEM_CACHE) >= _MASCOT_MEM_MAX_KEYS:
            stale = [k for k, v in _MASCOT_MEM_CACHE.items() if v["expires_at"] <= now]
            for k in stale[:100]:
                _MASCOT_MEM_CACHE.pop(k, None)
            if len(_MASCOT_MEM_CACHE) >= _MASCOT_MEM_MAX_KEYS:
                oldest = min(_MASCOT_MEM_CACHE.items(), key=lambda x: x[1]["expires_at"])[0]
                _MASCOT_MEM_CACHE.pop(oldest, None)
        _MASCOT_MEM_CACHE[normalized] = {
            "expires_at": now + ttl_seconds,
            "payload": payload,
        }


def _get_mascot_lock(normalized: str) -> threading.Lock:
    with _MASCOT_INFLIGHT_REGISTRY_LOCK:
        lock = _MASCOT_INFLIGHT_LOCKS.get(normalized)
        if lock is None:
            lock = threading.Lock()
            _MASCOT_INFLIGHT_LOCKS[normalized] = lock
            # Bound the lock registry so it can't grow unbounded on random
            # long-tail queries. LRU-ish trim: drop half when we hit 2000.
            if len(_MASCOT_INFLIGHT_LOCKS) > 2000:
                for k in list(_MASCOT_INFLIGHT_LOCKS.keys())[:1000]:
                    _MASCOT_INFLIGHT_LOCKS.pop(k, None)
        return lock


@router.post("/generate-mascot", response_model=GenerateMascotResponse)
def generate_mascot_endpoint(payload: GenerateMascotRequest, background_tasks: BackgroundTasks):
    """
    Generate a fun SVG mascot sticker for any search query using Vertex AI Gemini.
    Returns character name, emoji, tagline, accent color, and a complete SVG drawing.

    Uses a Redis-backed cache (with in-process fallback) keyed by the
    normalized query so repeated searches — even across users — return the
    same mascot instantly and never re-hit Gemini. Concurrent requests for
    the same query are coalesced via a single-flight lock so we make at most
    one Gemini call per query at a time.
    """
    normalized_key = _normalize_mascot_key(payload.query)
    started = time.perf_counter()

    cached = _read_mascot_cache(normalized_key)
    if cached is not None:
        logger.info(
            "generate_mascot cache=hit query=%s source=%s",
            payload.query[:80], cached.get("source"),
        )
        return GenerateMascotResponse(**cached)

    # Single-flight: coalesce concurrent identical requests so we only call
    # Gemini once per normalized query at a time.
    lock = _get_mascot_lock(normalized_key)
    with lock:
        cached = _read_mascot_cache(normalized_key)
        if cached is not None:
            logger.info(
                "generate_mascot cache=hit-after-wait query=%s", payload.query[:80],
            )
            return GenerateMascotResponse(**cached)

        character_name, emoji, tagline, accent_color, svg_code, source, fallback_used = generate_mascot_sticker(payload.query)
        latency_ms = (time.perf_counter() - started) * 1000

        response_payload = {
            "character_name": character_name,
            "emoji": emoji,
            "tagline": tagline,
            "accent_color": accent_color,
            "svg_code": svg_code,
            "source": source,
            "fallback_used": fallback_used,
        }

        # Cache successful Gemini responses for a long time (deterministic UX).
        # Cache fallbacks only briefly so we recover automatically when Gemini
        # is healthy again — this is what keeps the mascot from getting
        # "stuck" on the emoji-only fallback.
        if source == "gemini" and not fallback_used:
            _write_mascot_cache(normalized_key, response_payload, _mascot_ttl_success())
        else:
            _write_mascot_cache(normalized_key, response_payload, _mascot_ttl_fallback())

    logger.info(
        "generate_mascot cache=miss source=%s fallback=%s latency_ms=%.2f query=%s",
        source, fallback_used, latency_ms, payload.query[:80],
    )

    # Log usage in background so it never blocks the response (prevents 504 timeouts)
    background_tasks.add_task(
        _safe_log_ai_usage_bg,
        feature="generate_mascot",
        request_text=payload.query,
        response_text=svg_code,
        source=source,
        fallback_used=fallback_used,
        latency_ms=latency_ms,
    )

    return GenerateMascotResponse(**response_payload)
