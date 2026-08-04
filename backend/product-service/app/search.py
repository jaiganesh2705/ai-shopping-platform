"""
Product Search Service
Handles advanced product search with synonym expansion, filters, and relevance scoring
"""

import re
import hashlib
from typing import Any, Optional
from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session

from app.models import Category, Product, ProductAttribute, ProductImage, ProductSynonym, ProductKeyword


_STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "for",
    "from",
    "how",
    "i",
    "in",
    "is",
    "it",
    "me",
    "my",
    "of",
    "on",
    "or",
    "out",
    "place",
    "the",
    "to",
    "we",
    "with",
    "you",
}


def normalize_search_term(term: str) -> str:
    """
    Normalize search term: lowercase, remove extra whitespace, remove special chars
    
    Args:
        term: Raw search term
        
    Returns:
        Normalized term
    """
    # Lowercase and strip whitespace
    normalized = term.lower().strip()
    # Remove special characters except spaces and hyphens
    normalized = re.sub(r'[^\w\s\-]', '', normalized)
    # Remove extra whitespace
    normalized = re.sub(r'\s+', ' ', normalized)
    return normalized


def get_synonym_variations(db: Session, search_term: str, language_code: str = "en") -> list[str]:
    """
    Get all synonym variations for a search term
    
    Args:
        db: Database session
        search_term: Original search term
        language_code: Language code (default: 'en')
        
    Returns:
        List of terms including original and synonyms
    """
    normalized = normalize_search_term(search_term)
    
    # Get all synonyms for this term
    synonyms = (
        db.query(ProductSynonym.synonym)
        .filter(
            ProductSynonym.is_active.is_(True),
            ProductSynonym.language_code == language_code,
            or_(
                ProductSynonym.term == normalized,
                ProductSynonym.normalized_term == normalized,
            ),
        )
        .all()
    )
    
    # Build list of all terms (original + synonyms)
    all_terms = [normalized]
    all_terms.extend([syn[0] for syn in synonyms])
    
    # Remove duplicates while preserving order
    seen = set()
    unique_terms = []
    for term in all_terms:
        if term not in seen:
            seen.add(term)
            unique_terms.append(term)
    
    return unique_terms


def enhance_search_terms_with_keywords(
    db: Session,
    search_terms: list[str],
    max_terms: int = 20,
) -> list[str]:
    """
    Enhance search terms by including relevant product keywords.
    This helps find products even when keywords don't exactly match the query.
    
    Example: If user searches "moving supplies", this adds keywords like
    "boxes", "packing tape", "organizer" that are tagged on relevant products.
    
    Args:
        db: Database session
        search_terms: List of normalized search terms
        max_terms: Maximum total terms to include
        
    Returns:
        Enhanced list of search terms
    """
    if not search_terms:
        return []
    
    enhanced_terms = list(search_terms)  # Start with original terms
    seen = set(enhanced_terms)
    
    # For each search term, find high-priority keywords from products matching that term
    for term in search_terms:
        # Find product keywords that might be related
        related_keywords = db.query(ProductKeyword.keyword).filter(
            ProductKeyword.is_active.is_(True),
            ProductKeyword.priority >= 100,  # Only high-priority keywords
            or_(
                ProductKeyword.keyword.contains(term),
                ProductKeyword.product_id.in_(
                    db.query(Product.id).filter(
                        or_(
                            func.lower(Product.title).contains(term),
                            func.lower(Product.description).contains(term),
                            func.lower(Product.brand).contains(term),
                        )
                    )
                ),
            ),
        ).limit(5).all()
        
        for kw in related_keywords:
            if kw[0] not in seen and len(enhanced_terms) < max_terms:
                enhanced_terms.append(kw[0])
                seen.add(kw[0])
    
    return enhanced_terms[:max_terms]


def build_search_query(
    db: Session,
    search_term: Optional[str] = None,
    category_id: Optional[int] = None,
    brand: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    in_stock_only: bool = False,
) -> any:
    """
    Build a complex search query with filters
    
    Args:
        db: Database session
        search_term: Text to search for (title, description, brand)
        category_id: Filter by category ID
        brand: Filter by brand name
        min_price: Minimum price filter
        max_price: Maximum price filter
        in_stock_only: Only return products in stock
        
    Returns:
        SQLAlchemy query object
    """
    query = db.query(Product).filter(Product.is_active.is_(True))
    
    # Text search with synonym expansion
    if search_term:
        search_terms = get_synonym_variations(db, search_term)
        search_terms = enhance_search_terms_with_keywords(db, search_terms, max_terms=24)
        
        # Build OR conditions for title, description, and brand
        text_filters = []
        for term in search_terms:
            # Use ILIKE for case-insensitive search (PostgreSQL)
            # For SQLite compatibility, use lower() instead
            text_filters.append(
                func.lower(Product.title).contains(term.lower())
            )
            if term:  # Only add description filter for non-empty terms
                text_filters.append(
                    func.lower(Product.description).contains(term.lower())
                )
            text_filters.append(
                func.lower(Product.brand).contains(term.lower())
            )
        
        if text_filters:
            query = query.filter(or_(*text_filters))
    
    # Category filter
    if category_id:
        query = query.filter(Product.category_id == category_id)
    
    # Brand filter
    if brand:
        query = query.filter(func.lower(Product.brand) == brand.lower())
    
    # Price range filter
    if min_price is not None:
        query = query.filter(Product.price >= min_price)
    if max_price is not None:
        query = query.filter(Product.price <= max_price)
    
    # Stock filter
    if in_stock_only:
        query = query.filter(Product.stock_qty > 0)
    
    return query


def search_products_by_attribute(
    db: Session,
    attr_key: str,
    attr_value: str,
) -> list[int]:
    """
    Search for product IDs that have a specific attribute
    
    Args:
        db: Database session
        attr_key: Attribute key (e.g., 'color', 'size')
        attr_value: Attribute value
        
    Returns:
        List of product IDs matching the attribute
    """
    product_ids = (
        db.query(ProductAttribute.product_id)
        .filter(
            func.lower(ProductAttribute.attr_key) == attr_key.lower(),
            func.lower(ProductAttribute.attr_value) == attr_value.lower(),
        )
        .distinct()
        .all()
    )
    return [pid[0] for pid in product_ids]


def calculate_relevance_score(
    product: Product,
    search_term: str,
) -> float:
    """
    Calculate relevance score for a product based on search term match location
    
    Higher score = more relevant
    - Title match: highest relevance (weight: 3.0)
    - Brand match: medium relevance (weight: 2.0)
    - Description match: lower relevance (weight: 1.0)
    
    Args:
        product: Product object
        search_term: Normalized search term
        
    Returns:
        Relevance score (float)
    """
    score = 0.0
    term_lower = search_term.lower()
    
    # Bonus for title match (especially if it starts with the term)
    if product.title:
        title_lower = product.title.lower()
        if title_lower.startswith(term_lower):
            score += 3.0
        elif term_lower in title_lower:
            score += 2.5
    
    # Bonus for brand match
    if product.brand and term_lower in product.brand.lower():
        score += 2.0
    
    # Bonus for description match
    if product.description and term_lower in product.description.lower():
        score += 1.0
    
    # Add featured boost
    if product.is_featured:
        score += 0.5
    
    # Add rating boost (normalized to 0-1)
    if product.rating_avg:
        score += float(product.rating_avg) / 5.0
    
    return score


def search_products(
    db: Session,
    search_term: Optional[str] = None,
    category_id: Optional[int] = None,
    brand: Optional[str] = None,
    attr_key: Optional[str] = None,
    attr_value: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    in_stock_only: bool = False,
    limit: int = 20,
    offset: int = 0,
    sort_by: str = "relevance",  # relevance, price_asc, price_desc, newest, rating
) -> tuple[list[Product], int]:
    """
    Comprehensive product search with filters and sorting
    
    Args:
        db: Database session
        search_term: Text to search for
        category_id: Filter by category
        brand: Filter by brand
        attr_key: Attribute key to filter by
        attr_value: Attribute value to filter by
        min_price: Minimum price
        max_price: Maximum price
        in_stock_only: Only in-stock products
        limit: Results per page
        offset: Pagination offset
        sort_by: Sort order (relevance, price_asc, price_desc, newest, rating)
        
    Returns:
        Tuple of (products list, total count)
    """
    # Build base query
    query = build_search_query(
        db,
        search_term=search_term,
        category_id=category_id,
        brand=brand,
        min_price=min_price,
        max_price=max_price,
        in_stock_only=in_stock_only,
    )
    
    # Apply attribute filter if specified
    if attr_key and attr_value:
        attr_product_ids = search_products_by_attribute(db, attr_key, attr_value)
        if attr_product_ids:
            query = query.filter(Product.id.in_(attr_product_ids))
        else:
            # No products match this attribute
            return [], 0
    
    # Get total count before sorting/limiting
    total_count = query.with_entities(func.count(Product.id)).scalar() or 0
    
    # Apply sorting
    if sort_by == "price_asc":
        query = query.order_by(Product.price.asc())
    elif sort_by == "price_desc":
        query = query.order_by(Product.price.desc())
    elif sort_by == "newest":
        query = query.order_by(Product.created_at.desc())
    elif sort_by == "rating":
        query = query.order_by(Product.rating_avg.desc(), Product.rating_count.desc())
    else:  # relevance (default)
        # For relevance, sort by featured and updated_at as default
        # The relevance score will be calculated client-side or in post-processing
        query = query.order_by(Product.is_featured.desc(), Product.updated_at.desc())
    
    # Apply pagination
    products = query.offset(offset).limit(limit).all()
    
    # If sorting by relevance and we have a search term, calculate and re-sort
    if sort_by == "relevance" and search_term:
        normalized_term = normalize_search_term(search_term)
        products_with_scores = [
            (product, calculate_relevance_score(product, normalized_term))
            for product in products
        ]
        # Sort by relevance score descending
        products_with_scores.sort(key=lambda x: x[1], reverse=True)
        products = [p for p, _ in products_with_scores]
    
    return products, total_count


def _clean_terms(terms: list[str], max_terms: int = 12) -> list[str]:
    cleaned: list[str] = []
    seen: set[str] = set()

    for term in terms:
        normalized = normalize_search_term(term)
        if not normalized:
            continue

        for token in normalized.split():
            if len(token) < 3 or token in _STOPWORDS or token in seen:
                continue
            seen.add(token)
            cleaned.append(token)
            if len(cleaned) >= max_terms:
                return cleaned

    return cleaned


def _calculate_intent_score(product: Product, original_query: str, terms: list[str], categories: list[str]) -> float:
    score = calculate_relevance_score(product, normalize_search_term(original_query))

    title_lower = (product.title or "").lower()
    short_desc_lower = (product.short_description or "").lower()
    desc_lower = (product.description or "").lower()
    brand_lower = (product.brand or "").lower()
    category_name = (product.category.name.lower() if product.category and product.category.name else "")
    category_slug = (product.category.slug.lower() if product.category and product.category.slug else "")

    for term in terms:
        if term in title_lower:
            score += 1.6
        if term in short_desc_lower or term in desc_lower:
            score += 0.9
        if term in brand_lower:
            score += 0.7

    for category_term in categories:
        normalized_category_term = normalize_search_term(category_term)
        if not normalized_category_term:
            continue
        if normalized_category_term in category_name or normalized_category_term in category_slug:
            score += 2.5

    if product.stock_qty > 0:
        score += 0.2

    return score


def _tokenize_for_similarity(text: str) -> set[str]:
    normalized = normalize_search_term(text or "")
    if not normalized:
        return set()
    return {
        token
        for token in normalized.split()
        if len(token) >= 3 and token not in _STOPWORDS
    }


def _safe_float(value: object) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def _jaccard_similarity(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    union = left | right
    if not union:
        return 0.0
    return len(left & right) / len(union)


def _price_tone_score(price: float, sorted_prices: list[float], price_hint: str) -> float:
    if not sorted_prices:
        return 0.5

    if len(sorted_prices) == 1:
        percentile = 0.5
    else:
        index = 0
        for i, p in enumerate(sorted_prices):
            if p <= price:
                index = i
            else:
                break
        percentile = index / (len(sorted_prices) - 1)

    if price_hint == "budget":
        return 1.0 - percentile
    if price_hint == "premium":
        return percentile
    if price_hint == "mid":
        return max(0.0, 1.0 - abs(percentile - 0.5) * 2.0)
    return 0.5


def rerank_products_with_ai_signals(
    products: list[Product],
    original_query: str,
    intent_payload: dict,
    seed: str = "",
    embedding_similarity_by_product: Optional[dict[int, float]] = None,
    ranking_weights: Optional[dict[str, float]] = None,
) -> list[dict]:
    """
    Re-rank candidate products using an explainable AI-inspired ensemble score.

    Final score = intent_match + lexical_similarity + price_tone + deterministic_seed_tiebreak.
    """
    if not products:
        return []

    query_terms = _clean_terms([original_query] + (intent_payload.get("keywords") or []), max_terms=16)
    query_token_set = _tokenize_for_similarity(" ".join(query_terms + [original_query]))
    category_terms = _clean_terms(intent_payload.get("categories") or [], max_terms=6)
    price_hint = str(intent_payload.get("price_hint") or "unspecified").lower()

    prices = sorted(_safe_float(product.price) for product in products)
    embedding_similarity_by_product = embedding_similarity_by_product or {}

    effective_weights = {
        "intent": 0.52,
        "lexical": 0.33,
        "embedding": 0.0,
        "price": 0.15,
    }
    if ranking_weights:
        for key in ("intent", "lexical", "embedding", "price"):
            candidate = ranking_weights.get(key)
            if isinstance(candidate, (int, float)) and candidate >= 0:
                effective_weights[key] = float(candidate)

    total_weight = sum(effective_weights.values())
    if total_weight > 0:
        effective_weights = {key: value / total_weight for key, value in effective_weights.items()}

    raw_rows: list[dict] = []
    max_intent = 0.0
    for product in products:
        intent_score_raw = _calculate_intent_score(product, original_query, query_terms, category_terms)
        max_intent = max(max_intent, intent_score_raw)

        product_text = " ".join(
            [
                product.title or "",
                product.short_description or "",
                product.description or "",
                product.brand or "",
                product.category.name if product.category and product.category.name else "",
                product.category.slug if product.category and product.category.slug else "",
            ]
        )
        product_tokens = _tokenize_for_similarity(product_text)
        lexical_similarity = _jaccard_similarity(query_token_set, product_tokens)
        matched_keywords = sorted(list(query_token_set & product_tokens))[:6]

        price_signal = _price_tone_score(_safe_float(product.price), prices, price_hint)
        embedding_similarity = max(0.0, float(embedding_similarity_by_product.get(product.id, 0.0)))

        # Deterministic tie-breaker so same URL/state reproduces ordering exactly.
        seed_key = f"{seed}:{product.id}".encode("utf-8")
        seed_noise = (int(hashlib.sha256(seed_key).hexdigest()[:8], 16) % 1000) / 1_000_000.0

        raw_rows.append(
            {
                "product": product,
                "intent_score_raw": intent_score_raw,
                "lexical_similarity": lexical_similarity,
                "price_tone": price_signal,
                "embedding_similarity": embedding_similarity,
                "matched_keywords": matched_keywords,
                "seed_noise": seed_noise,
            }
        )

    normalization_base = max_intent if max_intent > 0 else 1.0

    ranked_rows: list[dict] = []
    for row in raw_rows:
        intent_normalized = min(1.0, row["intent_score_raw"] / normalization_base)
        lexical_similarity = row["lexical_similarity"]
        price_tone = row["price_tone"]
        embedding_similarity = row["embedding_similarity"]

        final_score = (
            effective_weights["intent"] * intent_normalized
            + effective_weights["lexical"] * lexical_similarity
            + effective_weights["embedding"] * embedding_similarity
            + effective_weights["price"] * price_tone
            + row["seed_noise"]
        )

        reasons: list[str] = []
        if row["matched_keywords"]:
            reasons.append(f"matches keywords: {', '.join(row['matched_keywords'][:3])}")
        if price_hint != "unspecified":
            reasons.append(f"aligned with {price_hint} price tone")
        if row["product"].is_featured:
            reasons.append("featured product quality signal")
        if row["product"].stock_qty > 0:
            reasons.append("currently in stock")

        if not reasons:
            reasons.append("strong blended intent and relevance fit")

        ranked_rows.append(
            {
                "product": row["product"],
                "score": round(final_score, 6),
                "reason_short": reasons[0],
                "reason_text": "; ".join(reasons),
                "signals": {
                    "intent_match": round(intent_normalized, 4),
                    "similarity": round(lexical_similarity, 4),
                    "embedding_similarity": round(embedding_similarity, 4),
                    "price_tone": round(price_tone, 4),
                },
                "intent_keywords": row["matched_keywords"],
            }
        )

    ranked_rows.sort(key=lambda x: x["score"], reverse=True)
    return ranked_rows


def search_products_with_intent(
    db: Session,
    original_query: str,
    intent_payload: dict,
    category_id: Optional[int] = None,
    brand: Optional[str] = None,
    attr_key: Optional[str] = None,
    attr_value: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    in_stock_only: bool = False,
    limit: int = 20,
    offset: int = 0,
    sort_by: str = "relevance",
) -> tuple[list[Product], int]:
    """
    Intent-aware search retrieval and ranking.

    Uses intent keywords to improve recall AND the intent-derived category
    mapping (see ``app.intent_category_map``) to constrain retrieval to the
    correct taxonomy branches — so a "living room decor" intent no longer
    leaks kitchen towels that happen to match a keyword.

    The category filter is skipped when:
      * the caller passed an explicit ``category_id`` (their choice wins), or
      * the mapping resolves to no categories (falls back to keyword-only
        recall, preserving today's behaviour).

    Also: if the category-constrained query returns zero products we
    automatically retry without the constraint so demos and long-tail
    queries never dead-end.
    """
    # Combine original query + AI-extracted keywords for text recall.
    raw_terms: list[str] = [original_query]
    raw_terms.extend(intent_payload.get("keywords") or [])
    # Note: intent_payload["categories"] are semantic labels, not DB names.
    # We consume them via app.intent_category_map to add a *taxonomic*
    # filter instead of mixing them into free-text recall.

    search_terms = _clean_terms(raw_terms)
    search_terms = enhance_search_terms_with_keywords(db, search_terms, max_terms=24)

    # ── Resolve semantic intent → real DB category IDs ──────────────────
    from app.intent_category_map import resolve_intent_to_categories

    resolved_ids: list[int] = []
    if category_id is None:
        # Only auto-apply when the caller hasn't already picked a category.
        # Display names are surfaced separately via the /search/intent
        # endpoint, so we only need the IDs here for filtering.
        resolved_ids, _ = resolve_intent_to_categories(db, intent_payload)

    def _apply_common_filters(q):
        """Filters that apply regardless of the recall strategy."""
        if category_id:
            q = q.filter(Product.category_id == category_id)
        if brand:
            q = q.filter(func.lower(Product.brand) == brand.lower())
        if min_price is not None:
            q = q.filter(Product.price >= min_price)
        if max_price is not None:
            q = q.filter(Product.price <= max_price)
        if in_stock_only:
            q = q.filter(Product.stock_qty > 0)
        return q

    def _build_query(apply_taxonomy: bool):
        q = db.query(Product).filter(Product.is_active.is_(True))
        recall_filters = []
        for term in search_terms:
            recall_filters.append(func.lower(Product.title).contains(term))
            recall_filters.append(func.lower(Product.short_description).contains(term))
            recall_filters.append(func.lower(Product.description).contains(term))
            recall_filters.append(func.lower(Product.brand).contains(term))

        if recall_filters:
            q = q.filter(or_(*recall_filters))
        else:
            # No usable text signal — fall back to lexical search entirely.
            q = build_search_query(
                db,
                search_term=original_query,
                category_id=category_id,
                brand=brand,
                min_price=min_price,
                max_price=max_price,
                in_stock_only=in_stock_only,
            )

        if apply_taxonomy and resolved_ids:
            q = q.filter(Product.category_id.in_(resolved_ids))

        return _apply_common_filters(q)

    # First attempt: text recall AND (when available) taxonomy constraint.
    query = _build_query(apply_taxonomy=True)

    if attr_key and attr_value:
        attr_product_ids = search_products_by_attribute(db, attr_key, attr_value)
        if attr_product_ids:
            query = query.filter(Product.id.in_(attr_product_ids))
        else:
            return [], 0

    total_count = query.with_entities(func.count(Product.id)).scalar() or 0

    # Graceful fallback: if the taxonomy constraint over-filtered, retry
    # without it so long-tail queries never dead-end.
    if total_count == 0 and resolved_ids:
        query = _build_query(apply_taxonomy=False)
        if attr_key and attr_value:
            attr_product_ids = search_products_by_attribute(db, attr_key, attr_value)
            if attr_product_ids:
                query = query.filter(Product.id.in_(attr_product_ids))
            else:
                return [], 0
        total_count = query.with_entities(func.count(Product.id)).scalar() or 0

    if total_count == 0:
        return [], 0

    # Pull a larger candidate set and then apply ranking in memory.
    candidate_size = min(max(limit * 5, 80), 400)
    candidates = query.limit(candidate_size).all()

    if sort_by == "price_asc":
        candidates.sort(key=lambda p: float(p.price))
    elif sort_by == "price_desc":
        candidates.sort(key=lambda p: float(p.price), reverse=True)
    elif sort_by == "newest":
        candidates.sort(key=lambda p: p.created_at, reverse=True)
    elif sort_by == "rating":
        candidates.sort(key=lambda p: (float(p.rating_avg), p.rating_count), reverse=True)
    else:
        candidates.sort(
            key=lambda p: _calculate_intent_score(p, original_query, search_terms, []),
            reverse=True,
        )

    paginated = candidates[offset : offset + limit]
    return paginated, total_count


def get_search_suggestions(
    db: Session,
    partial_term: str,
    limit: int = 10,
) -> list[str]:
    """
    Get autocomplete suggestions based on partial term
    Uses product titles, brands, and synonyms
    
    Args:
        db: Database session
        partial_term: Partial search term (e.g., "chai")
        limit: Max suggestions to return
        
    Returns:
        List of suggestion strings
    """
    if not partial_term or len(partial_term) < 2:
        return []
    
    partial_lower = partial_term.lower()
    
    suggestions_set = set()
    
    # Get suggestions from product titles
    title_suggestions = (
        db.query(Product.title)
        .filter(
            Product.is_active.is_(True),
            func.lower(Product.title).contains(partial_lower),
        )
        .distinct()
        .limit(limit)
        .all()
    )
    suggestions_set.update([t[0] for t in title_suggestions if t[0]])
    
    # Get suggestions from brands
    brand_suggestions = (
        db.query(Product.brand)
        .filter(
            Product.is_active.is_(True),
            Product.brand.isnot(None),
            func.lower(Product.brand).contains(partial_lower),
        )
        .distinct()
        .limit(limit)
        .all()
    )
    suggestions_set.update([b[0] for b in brand_suggestions if b[0]])
    
    # Get suggestions from synonyms
    synonym_suggestions = (
        db.query(ProductSynonym.synonym)
        .filter(
            ProductSynonym.is_active.is_(True),
            func.lower(ProductSynonym.synonym).contains(partial_lower),
        )
        .distinct()
        .limit(limit)
        .all()
    )
    suggestions_set.update([s[0] for s in synonym_suggestions if s[0]])
    
    # Convert to sorted list and limit
    suggestions = sorted(list(suggestions_set))[:limit]
    return suggestions


def get_available_filters(
    db: Session,
    search_term: Optional[str] = None,
    category_id: Optional[int] = None,
) -> dict:
    """
    Get available filter options for current search
    Useful for faceted search UI with AI-inferred attributes
    
    Args:
        db: Database session
        search_term: Current search term (optional)
        category_id: Current category filter (optional)
        
    Returns:
        Dictionary with available filters (brands, price range, AI attributes, etc.)
    """
    query = db.query(Product).filter(Product.is_active.is_(True))
    
    # Apply existing filters to narrow down options
    if search_term:
        search_terms = get_synonym_variations(db, search_term)
        text_filters = []
        for term in search_terms:
            text_filters.append(func.lower(Product.title).contains(term.lower()))
            text_filters.append(func.lower(Product.description).contains(term.lower()))
            text_filters.append(func.lower(Product.brand).contains(term.lower()))
        if text_filters:
            query = query.filter(or_(*text_filters))
    
    if category_id:
        query = query.filter(Product.category_id == category_id)
    
    # Get available brands
    brands = (
        query.with_entities(Product.brand)
        .filter(Product.brand.isnot(None))
        .distinct()
        .order_by(Product.brand.asc())
        .all()
    )
    
    # Get price range
    price_stats = (
        query.with_entities(
            func.min(Product.price).label("min_price"),
            func.max(Product.price).label("max_price"),
        )
        .first()
    )
    
    # Get available rating buckets (1-5 stars)
    rating_buckets = {
        "5_stars": query.filter(Product.rating_avg >= 4.5).with_entities(func.count(Product.id)).scalar() or 0,
        "4_stars": query.filter(Product.rating_avg.between(3.5, 4.49)).with_entities(func.count(Product.id)).scalar() or 0,
        "3_stars": query.filter(Product.rating_avg.between(2.5, 3.49)).with_entities(func.count(Product.id)).scalar() or 0,
        "below_3_stars": query.filter(Product.rating_avg < 2.5).with_entities(func.count(Product.id)).scalar() or 0,
    }
    
    # Extract AI-inferred color tones from product titles and descriptions
    color_tones = _extract_ai_facets(db, query, "color_tone")
    
    # Extract AI-inferred styles from product titles and descriptions  
    styles = _extract_ai_facets(db, query, "style")
    
    # Extract AI-inferred materials from product attributes/descriptions
    materials = _extract_ai_facets(db, query, "material")
    
    # Extract AI-inferred moods/vibes
    moods = _extract_ai_facets(db, query, "mood")
    
    # Get stock status distribution
    stock_status = {
        "in_stock": query.filter(Product.stock_qty > 0).with_entities(func.count(Product.id)).scalar() or 0,
        "low_stock": query.filter(Product.stock_qty.between(1, 10)).with_entities(func.count(Product.id)).scalar() or 0,
        "out_of_stock": query.filter(Product.stock_qty == 0).with_entities(func.count(Product.id)).scalar() or 0,
    }
    
    return {
        "brands": [b[0] for b in brands if b[0]],
        "price_range": {
            "min": float(price_stats.min_price) if price_stats.min_price else 0,
            "max": float(price_stats.max_price) if price_stats.max_price else 0,
        },
        "ratings": rating_buckets,
        "color_tones": color_tones,
        "styles": styles,
        "materials": materials,
        "moods": moods,
        "stock_status": stock_status,
    }


def _extract_ai_facets(db: Session, query: Any, facet_type: str) -> list[dict]:
    """
    Extract AI-inferred facet values from products.
    Maps product attributes to common facet categories.
    """
    facet_mapping = {
        "color_tone": {
            "keywords": ["white", "black", "grey", "brown", "natural", "beige", "dark", "light", "wood", "oak", "birch", "walnut", "bamboo", "rattan", "warm", "cool", "neutral"],
            "pattern": r"(white|black|grey|gray|brown|natural|beige|dark|light|wood|oak|birch|walnut|bamboo|rattan|warm|cool|neutral|silver|gold|copper|cream|ivory)"
        },
        "style": {
            "keywords": ["modern", "japandi", "minimalist", "traditional", "vintage", "scandinavian", "bohemian", "industrial", "contemporary", "rustic", "art deco"],
            "pattern": r"(modern|japandi|minimalist|minimal|traditional|vintage|scandinavian|bohemian|boho|industrial|contemporary|rustic|art deco|midcentury)"
        },
        "material": {
            "keywords": ["wood", "metal", "fabric", "leather", "glass", "plastic", "ceramic", "marble", "concrete", "bamboo", "rattan", "cotton"],
            "pattern": r"(wood|metal|fabric|leather|glass|plastic|ceramic|marble|concrete|bamboo|rattan|cotton|wool|linen|velvet)"
        },
        "mood": {
            "keywords": ["cozy", "elegant", "casual", "luxurious", "functional", "playful", "calm", "energetic", "sophisticated", "comfort", "warm"],
            "pattern": r"(cozy|cosy|elegant|casual|luxurious|luxury|functional|playful|calm|energetic|sophisticated|comfort|warm|cool|sleek|chic)"
        }
    }
    
    if facet_type not in facet_mapping:
        return []
    
    config = facet_mapping[facet_type]
    facet_counts: dict[str, int] = {}
    
    try:
        # Get all active products
        products = query.limit(500).all()
        for product in products:
            # Search in title, description, brand
            combined_text = f"{product.title or ''} {product.description or ''} {product.brand or ''}".lower()
            for keyword in config["keywords"]:
                if keyword.lower() in combined_text:
                    facet_counts[keyword] = facet_counts.get(keyword, 0) + 1
        
        # Return plain label strings sorted by count (frontend expects strings, not dicts)
        result = sorted(
            [facet for facet, count in facet_counts.items() if count > 0],
            key=lambda f: facet_counts[f],
            reverse=True,
        )
        return result[:10]
    except Exception:
        # Return empty list on error for graceful degradation
        return []
