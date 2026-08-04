"""
Search Analytics and Logging Routes
Logs user searches, tracks intent detection, and provides search insights
"""

import logging
import math
import os
import re
import json
from typing import Optional, Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, desc, and_, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.events import publish_analytics_event
from app.gcs_image_urls import resolve_image_url
from app.models import (
    AiCollection,
    AiCollectionEvent,
    AiCollectionItem,
    AiRankingWeight,
    CartSignal,
    Product,
    ProductImage,
    ProductCooccurrence,
    SearchQuery,
    UserRecentClick,
    UserRecentSearch,
    UserSearchHistory,
)
from app.schemas import (
    AiCollectionEventRequest,
    CartSignalLogRequest,
    LogClickRequest,
    LogSearchRequest,
    RecommendationItem,
    RecommendationResponse,
    RecentlyViewedItem,
    RecentlyViewedResponse,
    SearchHistoryResponse,
    SearchQueryAnalytics,
    TrendingSearchesResponse,
    UserRecentClickResponse,
    UserRecentSearchResponse,
)

logger = logging.getLogger("product-service.analytics")
router = APIRouter(prefix="/api/v1/analytics", tags=["search-analytics"])


def _get_or_create_default_ai_weights(db: Session) -> AiRankingWeight:
    row = db.query(AiRankingWeight).filter(AiRankingWeight.profile_name == "default").first()
    if row:
        return row

    row = AiRankingWeight(
        profile_name="default",
        intent_weight=0.42,
        lexical_weight=0.24,
        embedding_weight=0.22,
        price_weight=0.12,
        learning_rate=0.03,
        click_events=0,
        add_to_cart_events=0,
    )
    db.add(row)
    db.flush()
    return row


def _normalize_ai_weights(weights: dict[str, float]) -> dict[str, float]:
    cleaned = {key: max(0.02, float(value)) for key, value in weights.items()}
    total = sum(cleaned.values())
    if total <= 0:
        return {"intent": 0.42, "lexical": 0.24, "embedding": 0.22, "price": 0.12}
    return {key: value / total for key, value in cleaned.items()}


def _apply_ai_feedback_learning(
    row: AiRankingWeight,
    signal_map: dict[str, float],
    event_type: str,
) -> None:
    current = {
        "intent": float(row.intent_weight or 0.42),
        "lexical": float(row.lexical_weight or 0.24),
        "embedding": float(row.embedding_weight or 0.22),
        "price": float(row.price_weight or 0.12),
    }

    learning_rate = float(row.learning_rate or 0.03)
    reward_base = 1.0 if event_type == "click" else 1.9

    for key in current:
        component_signal = max(0.0, float(signal_map.get(key, 0.0)))
        current[key] = current[key] + (learning_rate * reward_base * component_signal)

    updated = _normalize_ai_weights(current)
    row.intent_weight = updated["intent"]
    row.lexical_weight = updated["lexical"]
    row.embedding_weight = updated["embedding"]
    row.price_weight = updated["price"]
    row.updated_from_feedback = True

    if event_type == "click":
        row.click_events = int(row.click_events or 0) + 1
    elif event_type == "add_to_cart":
        row.add_to_cart_events = int(row.add_to_cart_events or 0) + 1


def _normalize_query_text(query_text: str) -> str:
    return query_text.lower().strip()


def _upsert_user_recent_search(db: Session, request: LogSearchRequest, normalized_query: str) -> None:
    if request.user_id is None and not request.session_id:
        return

    query = db.query(UserRecentSearch).filter(UserRecentSearch.query_text == normalized_query)
    if request.user_id is not None:
        query = query.filter(UserRecentSearch.user_id == request.user_id)
    else:
        query = query.filter(UserRecentSearch.user_id.is_(None), UserRecentSearch.session_id == request.session_id)

    recent = query.first()
    if recent:
        recent.search_count += 1
        recent.intent = request.intent or recent.intent
        recent.last_result_count = request.result_count
        recent.last_searched_at = func.now()
    else:
        recent = UserRecentSearch(
            user_id=request.user_id,
            session_id=request.session_id,
            query_text=normalized_query,
            intent=request.intent,
            search_count=1,
            last_result_count=request.result_count,
            last_searched_at=func.now(),
        )
        db.add(recent)

    max_entries = int(os.getenv("ANALYTICS_MAX_RECENT_SEARCHES", "50"))
    if request.user_id is not None:
        scoped = db.query(UserRecentSearch).filter(UserRecentSearch.user_id == request.user_id)
    else:
        scoped = db.query(UserRecentSearch).filter(
            UserRecentSearch.user_id.is_(None),
            UserRecentSearch.session_id == request.session_id,
        )

    stale_rows = scoped.order_by(UserRecentSearch.last_searched_at.desc()).offset(max_entries).all()
    for stale in stale_rows:
        db.delete(stale)


def _upsert_user_recent_click(
    db: Session,
    user_id: Optional[int],
    session_id: Optional[str],
    product_id: int,
) -> UserRecentClick | None:
    if user_id is None and not session_id:
        return None

    query = db.query(UserRecentClick).filter(UserRecentClick.product_id == product_id)
    if user_id is not None:
        query = query.filter(UserRecentClick.user_id == user_id)
    else:
        query = query.filter(UserRecentClick.user_id.is_(None), UserRecentClick.session_id == session_id)

    recent_click = query.first()
    if recent_click:
        recent_click.click_count += 1
        recent_click.last_clicked_at = func.now()
    else:
        recent_click = UserRecentClick(
            user_id=user_id,
            session_id=session_id,
            product_id=product_id,
            click_count=1,
            last_clicked_at=func.now(),
        )
        db.add(recent_click)

    max_entries = int(os.getenv("ANALYTICS_MAX_RECENT_CLICKS", "50"))
    if user_id is not None:
        scoped = db.query(UserRecentClick).filter(UserRecentClick.user_id == user_id)
    else:
        scoped = db.query(UserRecentClick).filter(
            UserRecentClick.user_id.is_(None),
            UserRecentClick.session_id == session_id,
        )

    stale_rows = scoped.order_by(UserRecentClick.last_clicked_at.desc()).offset(max_entries).all()
    for stale in stale_rows:
        db.delete(stale)

    return recent_click


def _update_product_cooccurrence(
    db: Session,
    current_product_id: int,
    user_id: Optional[int],
    session_id: Optional[str],
) -> int:
    """Update pairwise cooccurrence counts using this user's/session's previous clicks."""
    if user_id is None and not session_id:
        return 0

    if user_id is not None:
        recent_clicks = db.query(UserRecentClick).filter(
            UserRecentClick.user_id == user_id,
            UserRecentClick.product_id != current_product_id,
        )
    else:
        recent_clicks = db.query(UserRecentClick).filter(
            UserRecentClick.user_id.is_(None),
            UserRecentClick.session_id == session_id,
            UserRecentClick.product_id != current_product_id,
        )

    previous_products = recent_clicks.order_by(UserRecentClick.last_clicked_at.desc()).limit(20).all()
    updated_pairs = 0

    for row in previous_products:
        a_id = min(current_product_id, row.product_id)
        b_id = max(current_product_id, row.product_id)
        if a_id == b_id:
            continue

        pair = db.query(ProductCooccurrence).filter(
            ProductCooccurrence.product_a_id == a_id,
            ProductCooccurrence.product_b_id == b_id,
        ).first()

        if pair:
            pair.cooccurrence_count += 1
            pair.last_updated_at = func.now()
            pair.score = pair.cooccurrence_count
        else:
            pair = ProductCooccurrence(
                product_a_id=a_id,
                product_b_id=b_id,
                cooccurrence_count=1,
                score=1,
                last_updated_at=func.now(),
            )
            db.add(pair)
        updated_pairs += 1

    return updated_pairs


def _identity_filter(user_id: Optional[int], session_id: Optional[str]) -> list[Any]:
    filters: list[Any] = []
    if user_id is not None:
        filters.append(UserSearchHistory.user_id == user_id)
    if session_id:
        filters.append(and_(UserSearchHistory.user_id.is_(None), UserSearchHistory.session_id == session_id))
    return filters


def _parse_weight(env_key: str, default_value: float) -> float:
    try:
        value = float(os.getenv(env_key, str(default_value)))
        if value < 0:
            return default_value
        return value
    except Exception:
        return default_value


def _tokenize_text(value: str) -> set[str]:
    stop_words = {
        "and",
        "for",
        "with",
        "the",
        "from",
        "this",
        "that",
        "home",
        "deco",
        "edition",
        "modern",
    }
    tokens = [token for token in re.split(r"[^a-z0-9]+", value.lower()) if len(token) >= 3]
    return {token for token in tokens if token not in stop_words}


def _product_semantic_text(product: Product) -> str:
    parts = [product.title or "", product.brand or "", product.short_description or ""]
    if product.category and product.category.name:
        parts.append(product.category.name)
    return " ".join(part.strip() for part in parts if part and part.strip())


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def _mean_vector(vectors: list[list[float]]) -> list[float]:
    if not vectors:
        return []
    dimensions = len(vectors[0])
    sums = [0.0] * dimensions
    for vector in vectors:
        if len(vector) != dimensions:
            continue
        for index, value in enumerate(vector):
            sums[index] += value
    count = max(len(vectors), 1)
    return [value / count for value in sums]


def _get_vertex_embeddings(texts: list[str]) -> list[list[float]]:
    project = os.getenv("VERTEX_PROJECT_ID") or os.getenv("GOOGLE_CLOUD_PROJECT")
    location = os.getenv("VERTEX_LOCATION") or os.getenv("GOOGLE_CLOUD_LOCATION") or "us-central1"
    model_name = os.getenv("VERTEX_EMBEDDING_MODEL", "text-embedding-005")
    if not project:
        raise RuntimeError("Missing VERTEX_PROJECT_ID or GOOGLE_CLOUD_PROJECT")

    import vertexai
    from vertexai.language_models import TextEmbeddingModel

    vertexai.init(project=project, location=location)
    model = TextEmbeddingModel.from_pretrained(model_name)

    vectors: list[list[float]] = []
    batch_size = 20
    for index in range(0, len(texts), batch_size):
        batch = texts[index : index + batch_size]
        embeddings = model.get_embeddings(batch)
        vectors.extend([entry.values for entry in embeddings])
    return vectors


def _build_embedding_candidates_for_seed_products(
    db: Session,
    seed_product_ids: set[int],
    limit: int,
) -> dict[int, float]:
    if not seed_product_ids:
        return {}

    seeds = db.query(Product).filter(Product.id.in_(list(seed_product_ids))).all()
    if not seeds:
        return {}

    candidates = (
        db.query(Product)
        .filter(Product.is_active.is_(True), Product.id.notin_(list(seed_product_ids)))
        .order_by(Product.updated_at.desc())
        .limit(max(limit * 20, 200))
        .all()
    )
    if not candidates:
        return {}

    seed_texts = [_product_semantic_text(product) for product in seeds]
    candidate_texts = [_product_semantic_text(product) for product in candidates]
    all_texts = seed_texts + candidate_texts
    vectors = _get_vertex_embeddings(all_texts)
    if len(vectors) != len(all_texts):
        return {}

    seed_vectors = vectors[: len(seed_texts)]
    candidate_vectors = vectors[len(seed_texts) :]
    seed_centroid = _mean_vector(seed_vectors)
    if not seed_centroid:
        return {}

    scores: dict[int, float] = {}
    for product, candidate_vector in zip(candidates, candidate_vectors):
        similarity = _cosine_similarity(seed_centroid, candidate_vector)
        if similarity > 0:
            scores[product.id] = similarity

    ordered = sorted(scores, key=lambda pid: scores[pid], reverse=True)[: max(limit * 3, 30)]
    return {pid: scores[pid] for pid in ordered}


def _build_token_overlap_candidates_for_seed_products(
    db: Session,
    seed_product_ids: set[int],
    limit: int,
) -> dict[int, float]:
    """Fallback semantic similarity using token overlap."""
    if not seed_product_ids:
        return {}

    seeds = db.query(Product).filter(Product.id.in_(list(seed_product_ids))).all()
    if not seeds:
        return {}

    seed_tokens: set[str] = set()
    seed_category_ids: set[int] = set()
    for seed in seeds:
        seed_tokens.update(_tokenize_text(seed.title or ""))
        seed_tokens.update(_tokenize_text(seed.brand or ""))
        if seed.category_id is not None:
            seed_category_ids.add(seed.category_id)

    if not seed_tokens and not seed_category_ids:
        return {}

    candidates = (
        db.query(Product)
        .filter(Product.is_active.is_(True), Product.id.notin_(list(seed_product_ids)))
        .order_by(Product.updated_at.desc())
        .limit(max(limit * 20, 200))
        .all()
    )

    scores: dict[int, float] = {}
    token_denominator = max(len(seed_tokens), 1)
    for candidate in candidates:
        candidate_tokens = _tokenize_text(candidate.title or "") | _tokenize_text(candidate.brand or "")
        overlap = len(seed_tokens & candidate_tokens)
        category_bonus = 1.0 if candidate.category_id in seed_category_ids else 0.0
        semantic_score = (overlap / token_denominator) + (0.2 * category_bonus)
        if semantic_score > 0:
            scores[candidate.id] = semantic_score

    ordered = sorted(scores, key=lambda pid: scores[pid], reverse=True)[: max(limit * 3, 30)]
    return {pid: scores[pid] for pid in ordered}


def _build_semantic_candidates_for_seed_products(
    db: Session,
    seed_product_ids: set[int],
    limit: int,
) -> dict[int, float]:
    try:
        return _build_embedding_candidates_for_seed_products(db=db, seed_product_ids=seed_product_ids, limit=limit)
    except Exception as exc:
        logger.warning("Embedding similarity fallback activated: %s", str(exc))
        return _build_token_overlap_candidates_for_seed_products(db=db, seed_product_ids=seed_product_ids, limit=limit)


def _build_cart_signal_scores(
    db: Session,
    seed_product_ids: set[int],
    user_id: Optional[int],
    session_id: Optional[str],
    limit: int,
) -> dict[int, float]:
    if user_id is None and not session_id:
        return {}

    query = db.query(CartSignal)
    if user_id is not None:
        query = query.filter(CartSignal.user_id == user_id)
    else:
        query = query.filter(CartSignal.user_id.is_(None), CartSignal.session_id == session_id)

    rows = query.order_by(CartSignal.occurred_at.desc()).limit(200).all()
    if not rows:
        return {}

    signal_weights = {
        "add": 1.5,
        "update_qty": 1.0,
        "remove": -0.8,
        "clear": -1.2,
    }

    scores: dict[int, float] = {}
    for row in rows:
        if row.product_id in seed_product_ids:
            continue
        weight = signal_weights.get(row.event_type, 0.5)
        strength = float(row.signal_strength or 1)
        quantity = max(int(row.quantity or 1), 1)
        scores[row.product_id] = scores.get(row.product_id, 0.0) + (weight * strength * quantity)

    positive_scores = {pid: score for pid, score in scores.items() if score > 0}
    ordered = sorted(positive_scores, key=lambda pid: positive_scores[pid], reverse=True)[: max(limit * 3, 30)]
    return {pid: positive_scores[pid] for pid in ordered}


def _merge_candidate_scores(
    cooccurrence_scores: dict[int, float],
    semantic_scores: dict[int, float],
) -> tuple[dict[int, float], dict[int, dict[str, float]]]:
    behavior_weight = _parse_weight("RECOMMENDER_BEHAVIOR_WEIGHT", 0.7)
    semantic_weight = _parse_weight("RECOMMENDER_SEMANTIC_WEIGHT", 0.3)

    all_product_ids = set(cooccurrence_scores) | set(semantic_scores)
    merged_scores: dict[int, float] = {}
    component_scores: dict[int, dict[str, float]] = {}

    for product_id in all_product_ids:
        behavior_score = cooccurrence_scores.get(product_id, 0.0)
        semantic_score = semantic_scores.get(product_id, 0.0)
        merged = (behavior_weight * behavior_score) + (semantic_weight * semantic_score)
        if merged <= 0:
            continue
        merged_scores[product_id] = merged
        component_scores[product_id] = {
            "behavior": round(behavior_score, 4),
            "semantic": round(semantic_score, 4),
            "combined": round(merged, 4),
        }

    return merged_scores, component_scores


def _get_primary_images_by_product(db: Session, product_ids: list[int]) -> dict[int, str]:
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
            resolved = resolve_image_url(image.image_url)
            if resolved:
                image_map[image.product_id] = resolved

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
                resolved = resolve_image_url(image.image_url)
                if resolved:
                    image_map[image.product_id] = resolved

    return image_map


def _clean_reason_seed_title(seed_title: str) -> str:
    """Normalize product titles for user-facing reason text."""
    cleaned = seed_title.strip()
    # Remove trailing quantity/unit suffixes such as:
    # "Curtains, 1 pair" -> "Curtains"
    # "Napkin Set 6 pcs" -> "Napkin Set"
    cleaned = re.sub(
        r"(?:\s*,\s*|\s+)(?:\d+\s*(?:x\s*)?)?(?:pair|pairs|pc|pcs|piece|pieces|set|sets|pack|packs)\b\s*$",
        "",
        cleaned,
        flags=re.IGNORECASE,
    ).strip(" ,")
    return cleaned


def _format_reason_text(seed_title: str | None) -> str | None:
    if not seed_title:
        return None
    cleaned = _clean_reason_seed_title(seed_title)
    if not cleaned:
        return None
    return f"Because you viewed {cleaned}"


def _format_search_reason_text(search_query: str | None) -> str | None:
    if not search_query:
        return None
    cleaned = search_query.strip()
    if not cleaned:
        return None
    return f"Because you searched {cleaned}"


def _get_latest_search_query(
    db: Session,
    user_id: Optional[int],
    session_id: Optional[str],
) -> str | None:
    query = db.query(UserRecentSearch)
    if user_id is not None:
        query = query.filter(UserRecentSearch.user_id == user_id)
    elif session_id:
        query = query.filter(
            UserRecentSearch.user_id.is_(None),
            UserRecentSearch.session_id == session_id,
        )
    else:
        return None

    latest_search = query.order_by(UserRecentSearch.last_searched_at.desc()).first()
    return latest_search.query_text if latest_search else None


@router.post("/search-log")
def log_search_query(
    request: LogSearchRequest,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """
    Log a user search query for analytics and personalization.
    Called by frontend after search results are displayed.
    """
    try:
        normalized_query = _normalize_query_text(request.query_text)

        # 1. Log to user_search_history (for personalization)
        history = UserSearchHistory(
            user_id=request.user_id,
            query_text=normalized_query,
            intent=request.intent,
            result_count=request.result_count,
            clicked_product_id=request.clicked_product_id,
            dwell_time_ms=request.dwell_time_ms,
            session_id=request.session_id,
        )
        db.add(history)

        # 2. Update or create search_queries aggregate
        search_query = db.query(SearchQuery).filter(
            SearchQuery.query_text == normalized_query
        ).first()

        if search_query:
            # Update existing query stats
            search_query.search_count += 1
            search_query.detected_intent = request.intent or search_query.detected_intent
            search_query.result_count_avg = (
                (search_query.result_count_avg or 0) * (search_query.search_count - 1)
                + request.result_count
            ) / search_query.search_count
            if request.clicked_product_id:
                search_query.top_clicked_product_id = request.clicked_product_id
            search_query.last_searched_at = func.now()

            # Mark as trending if searched 5+ times in last 24 hours
            recent_searches = db.query(func.count(UserSearchHistory.id)).filter(
                UserSearchHistory.query_text == normalized_query,
                UserSearchHistory.created_at >= func.now() - func.interval('24 hours'),
            ).scalar()
            search_query.is_trending = recent_searches >= 5
        else:
            # Create new search query entry
            search_query = SearchQuery(
                query_text=normalized_query,
                detected_intent=request.intent,
                search_count=1,
                result_count_avg=float(request.result_count),
                top_clicked_product_id=request.clicked_product_id,
                is_trending=False,
            )
            db.add(search_query)

        # 3. Update collapsed recent-search projection
        _upsert_user_recent_search(db=db, request=request, normalized_query=normalized_query)

        # 4. If click is provided with search event, update click projection + cooccurrence
        if request.clicked_product_id:
            _upsert_user_recent_click(
                db=db,
                user_id=request.user_id,
                session_id=request.session_id,
                product_id=request.clicked_product_id,
            )
            _update_product_cooccurrence(
                db=db,
                current_product_id=request.clicked_product_id,
                user_id=request.user_id,
                session_id=request.session_id,
            )

        db.commit()
        publish_analytics_event(
            event_type="search.logged",
            payload={
                "query_text": normalized_query,
                "intent": request.intent,
                "user_id": request.user_id,
                "session_id": request.session_id,
                "result_count": request.result_count,
                "clicked_product_id": request.clicked_product_id,
            },
        )
        logger.info(f"Logged search: query={request.query_text}, intent={request.intent}, results={request.result_count}")
        return {"status": "logged"}

    except Exception as e:
        db.rollback()
        logger.error(f"Error logging search: {str(e)}")
        # Analytics write failures should not break user-facing search flows.
        return {"status": "logged-fallback"}


@router.get("/user-search-history/{user_id}")
def get_user_search_history(
    user_id: int,
    limit: int = 20,
    offset: int = 0,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Get search history for a specific user (for personalization)"""
    try:
        total = db.query(func.count(UserSearchHistory.id)).filter(
            UserSearchHistory.user_id == user_id
        ).scalar()

        histories = db.query(UserSearchHistory).filter(
            UserSearchHistory.user_id == user_id
        ).order_by(
            UserSearchHistory.created_at.desc()
        ).limit(limit).offset(offset).all()

        return {
            "total_count": total,
            "limit": limit,
            "offset": offset,
            "items": [SearchHistoryResponse.from_orm(h) for h in histories],
        }

    except Exception as e:
        logger.error(f"Error fetching user search history: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/trending-searches")
def get_trending_searches(
    limit: int = 10,
    db: Session = Depends(get_db),
) -> TrendingSearchesResponse:
    """Get trending search queries (most searched in last 24 hours)"""
    try:
        trending = db.query(SearchQuery).filter(
            SearchQuery.is_trending == True
        ).order_by(
            SearchQuery.search_count.desc()
        ).limit(limit).all()

        return TrendingSearchesResponse(
            trending=[SearchQueryAnalytics.from_orm(t) for t in trending],
            total_count=len(trending),
        )

    except Exception as e:
        logger.error(f"Error fetching trending searches: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/search-analytics/{query}")
def get_search_analytics(
    query: str,
    db: Session = Depends(get_db),
) -> Optional[SearchQueryAnalytics]:
    """Get analytics for a specific search query"""
    try:
        search_query = db.query(SearchQuery).filter(
            func.lower(SearchQuery.query_text) == query.lower().strip()
        ).first()

        if not search_query:
            raise HTTPException(status_code=404, detail="Search query not found")

        return SearchQueryAnalytics.from_orm(search_query)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching search analytics: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/search-suggestions")
def get_search_suggestions(
    partial_query: str,
    limit: int = 10,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Get autocomplete suggestions based on previous searches.
    Suggests trending queries that start with partial_query
    """
    try:
        suggestions = db.query(SearchQuery.query_text).filter(
            SearchQuery.query_text.ilike(f"{partial_query.lower().strip()}%"),
            SearchQuery.is_trending == True,
        ).order_by(
            SearchQuery.search_count.desc()
        ).limit(limit).all()

        return {
            "suggestions": [s[0] for s in suggestions],
            "count": len(suggestions),
        }

    except Exception as e:
        logger.error(f"Error fetching search suggestions: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/low-result-queries")
def get_low_result_queries(
    threshold: int = 2,
    limit: int = 20,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Get search queries that return very few results.
    Useful for identifying gaps in product catalog
    """
    try:
        low_result_queries = db.query(SearchQuery).filter(
            SearchQuery.result_count_avg <= threshold
        ).order_by(
            SearchQuery.search_count.desc()
        ).limit(limit).all()

        return {
            "low_result_queries": [
                {
                    "query": q.query_text,
                    "result_count_avg": float(q.result_count_avg or 0),
                    "search_count": q.search_count,
                    "is_trending": q.is_trending,
                }
                for q in low_result_queries
            ],
            "total": len(low_result_queries),
        }

    except Exception as e:
        logger.error(f"Error fetching low result queries: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/click-log")
def log_click_event(
    request: LogClickRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Log product click and update recommendation training projections."""
    if request.user_id is None and not request.session_id:
        raise HTTPException(status_code=400, detail="Either user_id or session_id is required")

    try:
        product = db.query(Product.id).filter(Product.id == request.product_id, Product.is_active.is_(True)).first()
        if not product:
            raise HTTPException(status_code=404, detail="Product not found")

        recent_click = _upsert_user_recent_click(
            db=db,
            user_id=request.user_id,
            session_id=request.session_id,
            product_id=request.product_id,
        )
        updated_pairs = _update_product_cooccurrence(
            db=db,
            current_product_id=request.product_id,
            user_id=request.user_id,
            session_id=request.session_id,
        )

        # Backfill click into most recent matching search record when possible.
        history_filters = _identity_filter(request.user_id, request.session_id)
        if history_filters:
            history_query = db.query(UserSearchHistory).filter(or_(*history_filters))
            if request.query_text:
                history_query = history_query.filter(
                    UserSearchHistory.query_text == _normalize_query_text(request.query_text)
                )
            latest_history = history_query.order_by(UserSearchHistory.created_at.desc()).first()
            if latest_history:
                latest_history.clicked_product_id = request.product_id

        db.commit()
        publish_analytics_event(
            event_type="product.clicked",
            payload={
                "product_id": request.product_id,
                "user_id": request.user_id,
                "session_id": request.session_id,
                "query_text": _normalize_query_text(request.query_text) if request.query_text else None,
                "cooccurrence_pairs_updated": updated_pairs,
                "click_count": recent_click.click_count if recent_click else 0,
            },
        )

        return {
            "status": "logged",
            "product_id": request.product_id,
            "cooccurrence_pairs_updated": updated_pairs,
        }
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"Error logging click event: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/cart-signal-log")
def log_cart_signal_event(
    request: CartSignalLogRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Log cart interactions for recommendation personalization."""
    if request.user_id is None and not request.session_id:
        raise HTTPException(status_code=400, detail="Either user_id or session_id is required")

    try:
        product = db.query(Product.id).filter(Product.id == request.product_id, Product.is_active.is_(True)).first()
        if not product:
            raise HTTPException(status_code=404, detail="Product not found")

        strength_by_event = {
            "add": 1.2,
            "update_qty": 1.0,
            "remove": 0.6,
            "clear": 0.4,
        }

        row = CartSignal(
            user_id=request.user_id,
            session_id=request.session_id,
            product_id=request.product_id,
            event_type=request.event_type,
            quantity=request.quantity,
            cart_subtotal=request.cart_subtotal,
            signal_strength=strength_by_event.get(request.event_type, 1.0),
            occurred_at=func.now(),
        )
        db.add(row)
        db.commit()

        publish_analytics_event(
            event_type="cart.signal.logged",
            payload={
                "product_id": request.product_id,
                "event_type": request.event_type,
                "quantity": request.quantity,
                "user_id": request.user_id,
                "session_id": request.session_id,
                "cart_subtotal": request.cart_subtotal,
            },
        )
        return {
            "status": "logged",
            "product_id": request.product_id,
            "event_type": request.event_type,
        }
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"Error logging cart signal event: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/ai-collection-event")
def log_ai_collection_event(
    request: AiCollectionEventRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Log AI collection behavior events and adapt ranking blend weights online.

    - click: positive relevance signal
    - add_to_cart: stronger conversion signal
    """
    if request.user_id is None and not request.session_id:
        raise HTTPException(status_code=400, detail="Either user_id or session_id is required")

    try:
        collection = db.query(AiCollection).filter(AiCollection.collection_id == request.collection_id).first()
        if not collection:
            raise HTTPException(status_code=404, detail="AI collection not found")

        item_query = db.query(AiCollectionItem).filter(
            AiCollectionItem.collection_id == collection.id,
            AiCollectionItem.product_id == request.product_id,
        )
        if request.collection_item_id:
            item_query = item_query.filter(AiCollectionItem.id == request.collection_item_id)
        item = item_query.first()
        if not item:
            raise HTTPException(status_code=404, detail="Collection item not found")

        signal_weight_by_event = {
            "view": 0.3,
            "click": 1.0,
            "add_to_cart": 2.0,
        }
        row = AiCollectionEvent(
            collection_id=collection.id,
            collection_item_id=item.id,
            product_id=request.product_id,
            event_type=request.event_type,
            user_id=request.user_id,
            session_id=request.session_id,
            signal_weight=signal_weight_by_event.get(request.event_type, 1.0),
            context_query=request.context_query,
        )
        db.add(row)

        # Online update only for conversion-relevant events.
        if request.event_type in {"click", "add_to_cart"}:
            raw_signals = json.loads(item.ai_signals_json or "{}")
            learning_signals = {
                "intent": float(raw_signals.get("intent_match", 0.0)),
                "lexical": float(raw_signals.get("similarity", 0.0)),
                "embedding": float(raw_signals.get("embedding_similarity", 0.0)),
                "price": float(raw_signals.get("price_tone", 0.0)),
            }
            weights_row = _get_or_create_default_ai_weights(db)
            _apply_ai_feedback_learning(weights_row, learning_signals, request.event_type)

        db.commit()
        publish_analytics_event(
            event_type="ai.collection.event",
            payload={
                "collection_id": request.collection_id,
                "product_id": request.product_id,
                "event_type": request.event_type,
                "user_id": request.user_id,
                "session_id": request.session_id,
            },
        )
        return {
            "status": "logged",
            "collection_id": request.collection_id,
            "event_type": request.event_type,
        }
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"Error logging ai collection event: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/user-recent-searches")
def get_user_recent_searches(
    user_id: Optional[int] = None,
    session_id: Optional[str] = None,
    limit: int = 10,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Fast recent-search lookup for personalization and quick search chips."""
    if user_id is None and not session_id:
        raise HTTPException(status_code=400, detail="Either user_id or session_id is required")

    try:
        query = db.query(UserRecentSearch)
        if user_id is not None:
            query = query.filter(UserRecentSearch.user_id == user_id)
        else:
            query = query.filter(UserRecentSearch.user_id.is_(None), UserRecentSearch.session_id == session_id)

        rows = query.order_by(UserRecentSearch.last_searched_at.desc()).limit(limit).all()
        return {
            "items": [UserRecentSearchResponse.from_orm(row) for row in rows],
            "count": len(rows),
        }
    except Exception as e:
        logger.error(f"Error fetching user recent searches: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/user-recent-clicks")
def get_user_recent_clicks(
    user_id: Optional[int] = None,
    session_id: Optional[str] = None,
    limit: int = 10,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Fast recent-click lookup for recommendation seeding."""
    if user_id is None and not session_id:
        raise HTTPException(status_code=400, detail="Either user_id or session_id is required")

    try:
        query = db.query(UserRecentClick)
        if user_id is not None:
            query = query.filter(UserRecentClick.user_id == user_id)
        else:
            query = query.filter(UserRecentClick.user_id.is_(None), UserRecentClick.session_id == session_id)

        rows = query.order_by(UserRecentClick.last_clicked_at.desc()).limit(limit).all()
        return {
            "items": [UserRecentClickResponse.from_orm(row) for row in rows],
            "count": len(rows),
        }
    except Exception as e:
        logger.error(f"Error fetching user recent clicks: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/recently-viewed", response_model=RecentlyViewedResponse)
def get_recently_viewed_products(
    user_id: Optional[int] = None,
    session_id: Optional[str] = None,
    limit: int = 10,
    db: Session = Depends(get_db),
) -> RecentlyViewedResponse:
    """Return recently viewed products for Home page strip."""
    if user_id is None and not session_id:
        raise HTTPException(status_code=400, detail="Either user_id or session_id is required")

    try:
        recent_query = db.query(UserRecentClick)
        if user_id is not None:
            recent_query = recent_query.filter(UserRecentClick.user_id == user_id)
        else:
            recent_query = recent_query.filter(UserRecentClick.user_id.is_(None), UserRecentClick.session_id == session_id)

        recent_rows = recent_query.order_by(UserRecentClick.last_clicked_at.desc()).limit(max(limit * 4, 30)).all()
        if not recent_rows:
            return RecentlyViewedResponse(items=[], total_count=0, source="user-recent-clicks")

        deduped_rows: list[UserRecentClick] = []
        seen_product_ids: set[int] = set()
        for row in recent_rows:
            if row.product_id in seen_product_ids:
                continue
            seen_product_ids.add(row.product_id)
            deduped_rows.append(row)
            if len(deduped_rows) >= limit:
                break

        product_ids = [row.product_id for row in deduped_rows]
        products = db.query(Product).filter(Product.id.in_(product_ids), Product.is_active.is_(True)).all()
        product_map = {product.id: product for product in products}
        image_map = _get_primary_images_by_product(db, product_ids)

        items: list[RecentlyViewedItem] = []
        for row in deduped_rows:
            product = product_map.get(row.product_id)
            if not product:
                continue
            items.append(
                RecentlyViewedItem(
                    product_id=product.id,
                    title=product.title,
                    price=float(product.price),
                    currency=product.currency,
                    brand=product.brand,
                    image_url=image_map.get(product.id),
                    click_count=row.click_count,
                    last_viewed_at=row.last_clicked_at,
                )
            )

        return RecentlyViewedResponse(
            items=items,
            total_count=len(items),
            source="user-recent-clicks",
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching recently viewed products: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/recommendations/{product_id}", response_model=RecommendationResponse)
def get_product_recommendations(
    product_id: int,
    limit: int = 10,
    db: Session = Depends(get_db),
) -> RecommendationResponse:
    """Get collaborative-filtering recommendations for a specific product."""
    try:
        seed_product = db.query(Product).filter(Product.id == product_id).first()
        seed_reason_text = _format_reason_text(seed_product.title if seed_product else None)

        pairs = db.query(ProductCooccurrence).filter(
            or_(
                ProductCooccurrence.product_a_id == product_id,
                ProductCooccurrence.product_b_id == product_id,
            )
        ).order_by(ProductCooccurrence.cooccurrence_count.desc()).limit(limit * 3).all()

        cooccurrence_scores: dict[int, float] = {}
        for pair in pairs:
            candidate_id = pair.product_b_id if pair.product_a_id == product_id else pair.product_a_id
            cooccurrence_scores[candidate_id] = max(
                cooccurrence_scores.get(candidate_id, 0.0),
                float(pair.cooccurrence_count),
            )

        semantic_scores = _build_semantic_candidates_for_seed_products(
            db=db,
            seed_product_ids={product_id},
            limit=limit,
        )
        candidate_scores, component_scores = _merge_candidate_scores(
            cooccurrence_scores=cooccurrence_scores,
            semantic_scores=semantic_scores,
        )

        ordered_ids = sorted(candidate_scores, key=lambda pid: candidate_scores[pid], reverse=True)[:limit]
        if not ordered_ids:
            return RecommendationResponse(recommendations=[], total_count=0, source="cooccurrence")

        products = db.query(Product).filter(Product.id.in_(ordered_ids), Product.is_active.is_(True)).all()
        product_map = {p.id: p for p in products}
        image_map = _get_primary_images_by_product(db, ordered_ids) if ordered_ids else {}

        recommendations: list[RecommendationItem] = []
        for candidate_id in ordered_ids:
            product = product_map.get(candidate_id)
            if not product:
                continue
            image_url = image_map.get(product.id) if image_map else None
            recommendations.append(
                RecommendationItem(
                    product_id=product.id,
                    title=product.title,
                    price=float(product.price),
                    currency=product.currency,
                    brand=product.brand,
                    image_url=image_url or None,
                    score=round(candidate_scores[candidate_id], 2),
                    reason="because_you_clicked" if component_scores[candidate_id]["behavior"] >= component_scores[candidate_id]["semantic"] else "similar_to_recent",
                    reason_text=seed_reason_text if component_scores[candidate_id]["behavior"] >= component_scores[candidate_id]["semantic"] else None,
                    signals=component_scores[candidate_id],
                )
            )

        source = "hybrid-cooccurrence-semantic" if semantic_scores else "cooccurrence"

        return RecommendationResponse(
            recommendations=recommendations,
            total_count=len(recommendations),
            source=source,
        )
    except Exception as e:
        logger.error(f"Error fetching product recommendations: {str(e)}", exc_info=True)
        # Return empty recommendations instead of 500 error for graceful degradation
        return RecommendationResponse(recommendations=[], total_count=0, source="error-fallback")


@router.get("/personalized-recommendations", response_model=RecommendationResponse)
def get_personalized_recommendations(
    user_id: Optional[int] = None,
    session_id: Optional[str] = None,
    limit: int = 10,
    db: Session = Depends(get_db),
) -> RecommendationResponse:
    """Recommend products from user/session click history using cooccurrence signals."""
    if user_id is None and not session_id:
        raise HTTPException(status_code=400, detail="Either user_id or session_id is required")

    try:
        latest_search_query = _get_latest_search_query(
            db=db,
            user_id=user_id,
            session_id=session_id,
        )
        latest_search_reason_text = _format_search_reason_text(latest_search_query)

        recent_query = db.query(UserRecentClick)
        if user_id is not None:
            recent_query = recent_query.filter(UserRecentClick.user_id == user_id)
        else:
            recent_query = recent_query.filter(UserRecentClick.user_id.is_(None), UserRecentClick.session_id == session_id)

        seed_clicks = recent_query.order_by(UserRecentClick.last_clicked_at.desc()).limit(10).all()
        if not seed_clicks:
            return RecommendationResponse(recommendations=[], total_count=0, source="personalized-cooccurrence")

        seed_product_ids = {row.product_id for row in seed_clicks}
        seed_products = db.query(Product).filter(Product.id.in_(list(seed_product_ids))).all()
        seed_title_by_id = {product.id: product.title for product in seed_products}
        cooccurrence_scores: dict[int, float] = {}
        fallback_scores: dict[int, float] = {}
        behavior_seed_by_candidate: dict[int, tuple[int, float]] = {}

        for seed in seed_clicks:
            pairs = db.query(ProductCooccurrence).filter(
                or_(
                    ProductCooccurrence.product_a_id == seed.product_id,
                    ProductCooccurrence.product_b_id == seed.product_id,
                )
            ).order_by(ProductCooccurrence.cooccurrence_count.desc()).limit(30).all()

            for pair in pairs:
                candidate_id = pair.product_b_id if pair.product_a_id == seed.product_id else pair.product_a_id
                weighted_score = float(pair.cooccurrence_count) * max(seed.click_count, 1)
                fallback_scores[candidate_id] = fallback_scores.get(candidate_id, 0.0) + weighted_score
                existing = behavior_seed_by_candidate.get(candidate_id)
                if existing is None or weighted_score > existing[1]:
                    behavior_seed_by_candidate[candidate_id] = (seed.product_id, weighted_score)
                if candidate_id in seed_product_ids:
                    continue
                # Weight by explicit user affinity to the seed product.
                cooccurrence_scores[candidate_id] = cooccurrence_scores.get(candidate_id, 0.0) + weighted_score

        semantic_scores = _build_semantic_candidates_for_seed_products(
            db=db,
            seed_product_ids=seed_product_ids,
            limit=limit,
        )
        cart_signal_scores = _build_cart_signal_scores(
            db=db,
            seed_product_ids=seed_product_ids,
            user_id=user_id,
            session_id=session_id,
            limit=limit,
        )

        candidate_scores, component_scores = _merge_candidate_scores(
            cooccurrence_scores=cooccurrence_scores,
            semantic_scores=semantic_scores,
        )

        cart_weight = _parse_weight("RECOMMENDER_CART_WEIGHT", 0.2)
        for candidate_id, cart_score in cart_signal_scores.items():
            existing_total = candidate_scores.get(candidate_id, 0.0)
            merged_total = existing_total + (cart_weight * cart_score)
            if merged_total <= 0:
                continue
            candidate_scores[candidate_id] = merged_total
            if candidate_id not in component_scores:
                component_scores[candidate_id] = {
                    "behavior": 0.0,
                    "semantic": 0.0,
                    "combined": 0.0,
                }
            component_scores[candidate_id]["cart"] = round(cart_score, 4)
            component_scores[candidate_id]["combined"] = round(merged_total, 4)

        ordered_ids = sorted(candidate_scores, key=lambda pid: candidate_scores[pid], reverse=True)[:limit]
        source = "personalized-cooccurrence"
        score_map = candidate_scores
        component_map = component_scores

        # Sparse-history fallback: when all graph neighbors are already in seed set,
        # return strongest related products rather than empty recommendations.
        if not ordered_ids:
            ordered_ids = sorted(fallback_scores, key=lambda pid: fallback_scores[pid], reverse=True)[:limit]
            source = "personalized-cooccurrence-fallback"
            score_map = fallback_scores
            component_map = {
                pid: {
                    "behavior": round(fallback_scores[pid], 4),
                    "semantic": 0.0,
                    "combined": round(fallback_scores[pid], 4),
                }
                for pid in ordered_ids
            }

        if ordered_ids and semantic_scores and source == "personalized-cooccurrence":
            source = "hybrid-personalized-cooccurrence-semantic"

        if not ordered_ids:
            return RecommendationResponse(recommendations=[], total_count=0, source=source)

        products = db.query(Product).filter(Product.id.in_(ordered_ids), Product.is_active.is_(True)).all()
        product_map = {p.id: p for p in products}
        image_map = _get_primary_images_by_product(db, ordered_ids)

        # Build seed category / token index so we can pick a *relevant* seed for
        # each recommendation's reason text. Without this, cross-category noise
        # (e.g. a "Resealable bag" click surfacing "Bedroom furniture set of 4"
        # via weak cooccurrence) shows misleading "Because you viewed X" copy.
        seed_index_by_id: dict[int, dict[str, Any]] = {}
        for sp in seed_products:
            seed_index_by_id[sp.id] = {
                "title": sp.title,
                "category_id": sp.category_id,
                "tokens": _tokenize_text(sp.title or "") | _tokenize_text(sp.brand or ""),
            }

        def _pick_reason_seed(candidate: Product) -> tuple[str | None, str]:
            """Return (seed_title, match_quality) where match_quality is one of
            'category', 'token', 'weak'. 'weak' means no meaningful overlap —
            caller should fall back to a generic reason."""
            candidate_tokens = _tokenize_text(candidate.title or "") | _tokenize_text(candidate.brand or "")

            # Fast path — the seed that drove the cooccurrence score is trusted
            # only if it also shares a category with the candidate.
            top_seed_id = (behavior_seed_by_candidate.get(candidate.id) or (None,))[0]
            if top_seed_id is not None:
                top_seed_info = seed_index_by_id.get(top_seed_id)
                if (
                    top_seed_info
                    and candidate.category_id is not None
                    and top_seed_info["category_id"] == candidate.category_id
                ):
                    return top_seed_info["title"], "category"

            # Otherwise scan all seeds and prefer category match, then token overlap.
            category_seed: str | None = None
            token_seed: str | None = None
            best_token_overlap = 0
            for seed_id, seed_info in seed_index_by_id.items():
                if seed_id == candidate.id:
                    continue
                if (
                    candidate.category_id is not None
                    and seed_info["category_id"] == candidate.category_id
                ):
                    if category_seed is None:
                        category_seed = seed_info["title"]
                    continue
                overlap = len(seed_info["tokens"] & candidate_tokens)
                if overlap > best_token_overlap:
                    best_token_overlap = overlap
                    token_seed = seed_info["title"]

            if category_seed:
                return category_seed, "category"
            if token_seed:
                return token_seed, "token"
            return None, "weak"

        recommendations: list[RecommendationItem] = []
        for candidate_id in ordered_ids:
            product = product_map.get(candidate_id)
            if not product:
                continue
            behavior_score = component_map[candidate_id].get("behavior", 0.0)
            semantic_score = component_map[candidate_id].get("semantic", 0.0)
            cart_score = component_map[candidate_id].get("cart", 0.0)

            if cart_score > 0 and cart_score >= behavior_score and cart_score >= semantic_score:
                reason_code = "because_in_your_cart"
            elif behavior_score >= semantic_score:
                reason_code = "because_you_clicked"
            else:
                reason_code = "similar_to_recent"

            # Pick a seed whose category / tokens actually match the candidate.
            picked_title, match_quality = _pick_reason_seed(product)

            if reason_code == "because_in_your_cart":
                reason_text = "Because it's in your cart"
            elif reason_code == "because_you_clicked" and match_quality in ("category", "token"):
                reason_text = _format_reason_text(picked_title)
            elif reason_code == "similar_to_recent" and match_quality in ("category", "token"):
                reason_text = _format_reason_text(picked_title)
            else:
                # No trustworthy seed link — use a generic, honest reason
                # instead of a misleading "Because you viewed <unrelated>".
                if product.category and product.category.name:
                    reason_text = f"Popular in {product.category.name}"
                elif latest_search_reason_text:
                    reason_text = latest_search_reason_text
                else:
                    reason_text = "Recommended for you"

            recommendations.append(
                RecommendationItem(
                    product_id=product.id,
                    title=product.title,
                    price=float(product.price),
                    currency=product.currency,
                    brand=product.brand,
                    image_url=image_map.get(candidate_id),
                    score=round(score_map[candidate_id], 2),
                    reason=reason_code,
                    reason_text=reason_text,
                    signals=component_map[candidate_id],
                )
            )

        return RecommendationResponse(
            recommendations=recommendations,
            total_count=len(recommendations),
            source=source,
        )
    except Exception as e:
        logger.error(f"Error fetching personalized recommendations: {str(e)}", exc_info=True)
        # Return empty recommendations instead of 500 error for graceful degradation
        return RecommendationResponse(recommendations=[], total_count=0, source="error-fallback")
