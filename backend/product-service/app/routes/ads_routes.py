"""Ad and announcement endpoints for homepage placements."""

from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from app.ai_ads import generate_home_ads
from app.database import get_db
from app.gcs_image_urls import resolve_image_url
from app.models import Category, Product, ProductImage, SearchQuery, UserRecentClick
from app.schemas import HomeAdsResponse, HomeAnnouncementItem

router = APIRouter(prefix="/api/v1/ads", tags=["ads"])
logger = logging.getLogger("product-service.ads")

_CACHE_LOCK = threading.Lock()
_CACHE: dict[str, dict[str, Any]] = {}
_CACHE_MAX_KEYS = 500

_REDIS_CLIENT = None


def _safe_token(raw: str, fallback: str) -> str:
    token = re.sub(r"[^a-zA-Z0-9_.:-]", "-", (raw or "").strip())
    token = token.strip(".-_")
    return token[:64] or fallback


def _get_cache_namespace() -> str:
    return _safe_token(os.getenv("AD_COPY_CACHE_NAMESPACE", "home-announcements"), "home-announcements")


def _get_cache_version() -> str:
    return _safe_token(os.getenv("AD_COPY_CACHE_VERSION", "v1"), "v1")


def _get_redis_client():
    global _REDIS_CLIENT
    if _REDIS_CLIENT is not None:
        return _REDIS_CLIENT

    redis_url = os.getenv("REDIS_URL", "").strip()
    if not redis_url:
        return None

    try:
        import redis

        client = redis.Redis.from_url(redis_url, decode_responses=True)
        client.ping()
        _REDIS_CLIENT = client
        logger.info("ads cache backend initialized: redis")
        return _REDIS_CLIENT
    except Exception as exc:  # noqa: BLE001
        logger.warning("Redis unavailable, using in-memory cache fallback: %s", exc)
        _REDIS_CLIENT = None
        return None


def _cache_key_for_redis(key: str) -> str:
    namespace = _get_cache_namespace()
    version = _get_cache_version()
    return f"ads:{namespace}:{version}:{key}"


def _get_ttl_seconds() -> int:
    raw = os.getenv("AD_COPY_CACHE_TTL_SEC", "180").strip()
    try:
        return max(30, min(3600, int(raw)))
    except ValueError:
        return 180


def _cache_key(user_id: Optional[int], session_id: Optional[str], limit: int, include_images: bool) -> str:
    namespace = _get_cache_namespace()
    version = _get_cache_version()
    return f"ns:{namespace}|ver:{version}|uid:{user_id or 'anon'}|sid:{session_id or 'none'}|l:{limit}|img:{int(include_images)}"


def _read_cache(key: str) -> dict[str, Any] | None:
    redis_client = _get_redis_client()
    if redis_client is not None:
        try:
            redis_payload = redis_client.get(_cache_key_for_redis(key))
            if redis_payload:
                parsed = json.loads(redis_payload)
                if isinstance(parsed, dict):
                    return parsed
        except Exception as exc:  # noqa: BLE001
            logger.warning("Redis read failed, falling back to memory cache: %s", exc)

    now = time.time()
    with _CACHE_LOCK:
        row = _CACHE.get(key)
        if not row:
            return None
        if row["expires_at"] <= now:
            _CACHE.pop(key, None)
            return None
        return row["payload"]


def _write_cache(key: str, payload: dict[str, Any]) -> None:
    ttl = _get_ttl_seconds()
    redis_client = _get_redis_client()
    if redis_client is not None:
        try:
            redis_client.setex(_cache_key_for_redis(key), ttl, json.dumps(payload))
            return
        except Exception as exc:  # noqa: BLE001
            logger.warning("Redis write failed, falling back to memory cache: %s", exc)

    now = time.time()
    with _CACHE_LOCK:
        if len(_CACHE) >= _CACHE_MAX_KEYS:
            stale_keys = [k for k, v in _CACHE.items() if v["expires_at"] <= now]
            for stale in stale_keys[:100]:
                _CACHE.pop(stale, None)
            if len(_CACHE) >= _CACHE_MAX_KEYS:
                oldest_key = min(_CACHE.items(), key=lambda x: x[1]["expires_at"])[0]
                _CACHE.pop(oldest_key, None)

        _CACHE[key] = {
            "expires_at": now + ttl,
            "payload": payload,
        }


def _get_primary_images_by_product(db: Session, product_ids: list[int]) -> dict[int, str]:
    if not product_ids:
        return {}

    rows = (
        db.query(ProductImage)
        .filter(ProductImage.product_id.in_(product_ids))
        .order_by(ProductImage.product_id.asc(), ProductImage.is_primary.desc(), ProductImage.display_order.asc(), ProductImage.id.asc())
        .all()
    )

    image_map: dict[int, str] = {}
    for row in rows:
        if row.product_id not in image_map:
            image_map[row.product_id] = resolve_image_url(row.image_url)
    return image_map


def _collect_signal_payload(db: Session, user_id: Optional[int], session_id: Optional[str], include_images: bool) -> dict[str, Any]:
    click_query = db.query(UserRecentClick)
    if user_id is not None:
        click_query = click_query.filter(UserRecentClick.user_id == user_id)
    elif session_id:
        click_query = click_query.filter(UserRecentClick.user_id.is_(None), UserRecentClick.session_id == session_id)
    else:
        click_query = click_query.filter(False)

    seed_clicks = click_query.order_by(UserRecentClick.last_clicked_at.desc()).limit(20).all()
    seed_product_ids = [row.product_id for row in seed_clicks]

    top_categories: list[dict[str, Any]] = []
    if seed_product_ids:
        cat_rows = (
            db.query(Category.id, Category.name, Category.slug, func.count(Product.id).label("score"))
            .join(Product, Product.category_id == Category.id)
            .filter(Product.id.in_(seed_product_ids), Category.is_active.is_(True))
            .group_by(Category.id, Category.name, Category.slug)
            .order_by(desc("score"), Category.name.asc())
            .limit(3)
            .all()
        )
        top_categories = [
            {"id": row.id, "name": row.name, "slug": row.slug, "score": int(row.score or 0)}
            for row in cat_rows
        ]

    category_ids = [c["id"] for c in top_categories]
    product_query = db.query(Product).filter(Product.is_active.is_(True), Product.stock_qty > 0)
    if category_ids:
        product_query = product_query.filter(Product.category_id.in_(category_ids))

    picks = (
        product_query.order_by(Product.is_featured.desc(), Product.rating_avg.desc(), Product.updated_at.desc())
        .limit(24)
        .all()
    )

    if not picks:
        picks = (
            db.query(Product)
            .filter(Product.is_active.is_(True), Product.stock_qty > 0)
            .order_by(Product.is_featured.desc(), Product.updated_at.desc())
            .limit(24)
            .all()
        )

    image_map = _get_primary_images_by_product(db, [p.id for p in picks]) if include_images else {}

    product_signals = [
        {
            "product_id": p.id,
            "title": p.title,
            "category_id": p.category_id,
            "price": float(p.price),
            "currency": p.currency,
            "is_featured": bool(p.is_featured),
            "image_url": image_map.get(p.id),
        }
        for p in picks[:8]
    ]

    trending = (
        db.query(SearchQuery.query_text)
        .filter(SearchQuery.is_trending.is_(True))
        .order_by(SearchQuery.search_count.desc(), SearchQuery.updated_at.desc())
        .limit(5)
        .all()
    )
    trending_terms = [row.query_text for row in trending if row.query_text]

    return {
        "top_categories": top_categories,
        "product_signals": product_signals,
        "trending_terms": trending_terms,
        "identity": {
            "user_id": user_id,
            "session_id": session_id,
        },
    }


@router.get("/home-announcements", response_model=HomeAdsResponse)
def get_home_announcements(
    user_id: Optional[int] = Query(default=None),
    session_id: Optional[str] = Query(default=None, max_length=100),
    limit: int = Query(default=3, ge=1, le=6),
    include_images: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> HomeAdsResponse:
    """Generate AI announcement cards for home page bands with per-user/session cache."""
    if user_id is None and not session_id:
        # Allow anonymous call but keep deterministic cache key.
        session_id = "anonymous"

    key = _cache_key(user_id=user_id, session_id=session_id, limit=limit, include_images=include_images)
    cached = _read_cache(key)
    if cached:
        return HomeAdsResponse(**cached, cache_hit=True)

    try:
        signal_payload = _collect_signal_payload(
            db=db,
            user_id=user_id,
            session_id=session_id,
            include_images=include_images,
        )

        cards, source, fallback_used = generate_home_ads(
            signal=signal_payload,
            limit=limit,
            include_images=include_images,
        )

        items = [HomeAnnouncementItem(**card) for card in cards]
        payload = {
            "version": "v1",
            "source": source,
            "fallback_used": fallback_used,
            "cache_hit": False,
            "generated_at": int(time.time()),
            "announcements": items,
        }
        _write_cache(key, payload)
        return HomeAdsResponse(**payload)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Failed to generate home announcements: {exc}")
