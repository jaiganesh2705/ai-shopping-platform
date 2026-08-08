"""Ad and announcement endpoints for homepage placements."""

from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
from datetime import datetime, timezone
from typing import Any, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from app.ai_ads import generate_home_ads
from app.database import get_db
from app.gcs_image_urls import resolve_image_url
from app.models import Category, Product, ProductImage, SearchQuery, UserRecentClick
from app.schemas import (
    BudgetGameCompleteRequest,
    BudgetGameCompleteResponse,
    BudgetGameOption,
    BudgetGameReward,
    BudgetGameRound,
    BudgetGameStartRequest,
    BudgetGameStartResponse,
    BudgetGameSubmitRequest,
    BudgetGameSubmitResponse,
    HomeAdsResponse,
    HomeAnnouncementItem,
)

router = APIRouter(prefix="/api/v1/ads", tags=["ads"])
logger = logging.getLogger("product-service.ads")

_CACHE_LOCK = threading.Lock()
_CACHE: dict[str, dict[str, Any]] = {}
_CACHE_MAX_KEYS = 500

_GAME_LOCK = threading.Lock()
_GAME_CACHE: dict[str, dict[str, Any]] = {}
_GAME_TTL_SECONDS = 900
LOYALTY_SERVICE_URL = os.getenv("LOYALTY_SERVICE_URL", "http://loyalty-service:8000").rstrip("/")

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


def _budget_game_key(game_session_id: str) -> str:
    namespace = _get_cache_namespace()
    version = _get_cache_version()
    return f"ads:budget-game:{namespace}:{version}:{game_session_id}"


def _daily_reward_key(identity_key: str, day_key: str) -> str:
    namespace = _get_cache_namespace()
    version = _get_cache_version()
    return f"ads:budget-game-reward:{namespace}:{version}:{identity_key}:{day_key}"


def _read_budget_game(game_session_id: str) -> dict[str, Any] | None:
    redis_client = _get_redis_client()
    if redis_client is not None:
        try:
            payload = redis_client.get(_budget_game_key(game_session_id))
            if payload:
                parsed = json.loads(payload)
                if isinstance(parsed, dict):
                    return parsed
        except Exception as exc:  # noqa: BLE001
            logger.warning("Redis budget game read failed, using memory fallback: %s", exc)

    now = time.time()
    with _GAME_LOCK:
        row = _GAME_CACHE.get(game_session_id)
        if not row:
            return None
        if row.get("expires_at", 0) <= now:
            _GAME_CACHE.pop(game_session_id, None)
            return None
        return row.get("payload")


def _write_budget_game(game_session_id: str, payload: dict[str, Any]) -> None:
    redis_client = _get_redis_client()
    if redis_client is not None:
        try:
            redis_client.setex(_budget_game_key(game_session_id), _GAME_TTL_SECONDS, json.dumps(payload))
            return
        except Exception as exc:  # noqa: BLE001
            logger.warning("Redis budget game write failed, using memory fallback: %s", exc)

    now = time.time()
    with _GAME_LOCK:
        _GAME_CACHE[game_session_id] = {
            "expires_at": now + _GAME_TTL_SECONDS,
            "payload": payload,
        }


def _is_daily_reward_used(identity_key: str) -> bool:
    day_key = datetime.now(timezone.utc).strftime("%Y%m%d")
    reward_key = _daily_reward_key(identity_key, day_key)
    redis_client = _get_redis_client()

    if redis_client is not None:
        try:
            return bool(redis_client.exists(reward_key))
        except Exception as exc:  # noqa: BLE001
            logger.warning("Redis reward check failed, using memory fallback: %s", exc)

    now = time.time()
    with _GAME_LOCK:
        row = _GAME_CACHE.get(reward_key)
        if not row:
            return False
        if row.get("expires_at", 0) <= now:
            _GAME_CACHE.pop(reward_key, None)
            return False
        return True


def _mark_daily_reward_used(identity_key: str) -> None:
    day_key = datetime.now(timezone.utc).strftime("%Y%m%d")
    reward_key = _daily_reward_key(identity_key, day_key)
    ttl = 86400
    redis_client = _get_redis_client()

    if redis_client is not None:
        try:
            redis_client.setex(reward_key, ttl, "1")
            return
        except Exception as exc:  # noqa: BLE001
            logger.warning("Redis reward mark failed, using memory fallback: %s", exc)

    now = time.time()
    with _GAME_LOCK:
        _GAME_CACHE[reward_key] = {
            "expires_at": now + ttl,
            "payload": {"value": "1"},
        }


def _issue_loyalty_coupon(
    *,
    template_code: str,
    issued_by: str,
    issued_ref: str,
    user_id: int | None,
    session_id: str | None,
    prefix: str,
) -> str | None:
    payload = json.dumps(
        {
            "template_code": template_code,
            "issued_by": issued_by,
            "issued_ref": issued_ref,
            "user_id": user_id,
            "session_id": session_id,
            "prefix": prefix,
        }
    ).encode("utf-8")

    request = Request(
        f"{LOYALTY_SERVICE_URL}/api/v1/coupon/issue",
        data=payload,
        method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )

    try:
        with urlopen(request, timeout=4) as response:  # nosec - URL is configured internal service endpoint.
            body = json.loads(response.read().decode("utf-8"))
            if isinstance(body, dict) and body.get("coupon_code"):
                return str(body["coupon_code"])
            return None
    except (HTTPError, URLError, TimeoutError, ValueError):
        return None


def _compute_budget_game_score(final_total: float, target_budget: float, selected_categories: set[str]) -> int:
    if final_total <= target_budget:
        base = 100
    elif final_total <= target_budget * 1.10:
        base = 70
    else:
        base = 40

    diversity_bonus = min(20, max(0, (len(selected_categories) - 1) * 10))
    return min(120, base + diversity_bonus)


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


def _build_budget_game_rounds(
    db: Session,
    rounds_total: int,
    options_per_round: int,
    room_type: str,
) -> tuple[str, list[dict[str, Any]]]:
    token_candidates = [token for token in re.split(r"[^a-z0-9]+", room_type.lower()) if token]
    if not token_candidates:
        token_candidates = ["living"]

    query = db.query(Product).filter(Product.is_active.is_(True), Product.stock_qty > 0)
    for token in token_candidates[:3]:
        query = query.filter(
            func.lower(Product.title).contains(token)
            | func.lower(func.coalesce(Product.short_description, "")).contains(token)
            | func.lower(func.coalesce(Product.description, "")).contains(token)
        )

    max_items = rounds_total * options_per_round * 4
    products = (
        query.order_by(Product.is_featured.desc(), Product.rating_avg.desc(), Product.updated_at.desc())
        .limit(max_items)
        .all()
    )
    if len(products) < rounds_total * options_per_round:
        products = (
            db.query(Product)
            .filter(Product.is_active.is_(True), Product.stock_qty > 0)
            .order_by(Product.is_featured.desc(), Product.rating_avg.desc(), Product.updated_at.desc())
            .limit(max_items)
            .all()
        )

    product_ids = [product.id for product in products]
    image_map = _get_primary_images_by_product(db, product_ids)

    currency = products[0].currency if products else "JPY"
    rounds: list[dict[str, Any]] = []
    cursor = 0
    for idx in range(rounds_total):
        options: list[dict[str, Any]] = []
        while cursor < len(products) and len(options) < options_per_round:
            product = products[cursor]
            cursor += 1
            options.append(
                {
                    "product_id": product.id,
                    "title": product.title,
                    "price": float(product.price),
                    "currency": product.currency,
                    "image_url": image_map.get(product.id),
                    "category_name": product.category.name if getattr(product, "category", None) else None,
                }
            )

        if len(options) < options_per_round:
            break
        rounds.append({"round_number": idx + 1, "options": options})

    return currency, rounds


@router.post("/games/budget/start", response_model=BudgetGameStartResponse)
def start_budget_game(payload: BudgetGameStartRequest, db: Session = Depends(get_db)) -> BudgetGameStartResponse:
    user_id = payload.user_id
    session_id = payload.session_id or "anonymous"

    currency, rounds = _build_budget_game_rounds(
        db=db,
        rounds_total=payload.rounds,
        options_per_round=payload.options_per_round,
        room_type=payload.room_type,
    )
    if not rounds:
        raise HTTPException(status_code=404, detail="Not enough products to start budget challenge")

    game_session_id = f"bg-{uuid4().hex[:16]}"
    game_payload = {
        "game_session_id": game_session_id,
        "user_id": user_id,
        "session_id": session_id,
        "room_type": payload.room_type,
        "target_budget": float(payload.target_budget),
        "currency": currency,
        "rounds_total": len(rounds),
        "options_per_round": payload.options_per_round,
        "rounds": rounds,
        "selections": {},
        "reward_claimed": False,
    }
    _write_budget_game(game_session_id, game_payload)

    return BudgetGameStartResponse(
        game_session_id=game_session_id,
        room_type=payload.room_type,
        target_budget=float(payload.target_budget),
        currency=currency,
        rounds_total=len(rounds),
        options_per_round=payload.options_per_round,
        rounds=[BudgetGameRound(round_number=r["round_number"], options=[BudgetGameOption(**o) for o in r["options"]]) for r in rounds],
        expires_in_sec=_GAME_TTL_SECONDS,
    )


@router.post("/games/budget/submit", response_model=BudgetGameSubmitResponse)
def submit_budget_game_round(payload: BudgetGameSubmitRequest) -> BudgetGameSubmitResponse:
    game = _read_budget_game(payload.game_session_id)
    if not game:
        raise HTTPException(status_code=404, detail="Budget game session not found or expired")

    rounds = game.get("rounds", [])
    if payload.round_number > len(rounds):
        raise HTTPException(status_code=400, detail="Invalid round number")

    round_payload = rounds[payload.round_number - 1]
    selected = next((opt for opt in round_payload.get("options", []) if int(opt.get("product_id", 0)) == payload.selected_product_id), None)
    if not selected:
        raise HTTPException(status_code=400, detail="Selected product is not part of the round options")

    selections = game.get("selections", {})
    selections[str(payload.round_number)] = {
        "product_id": payload.selected_product_id,
        "price": float(selected.get("price", 0)),
        "category_name": selected.get("category_name") or "",
    }
    game["selections"] = selections
    _write_budget_game(payload.game_session_id, game)

    running_total = sum(float(item.get("price", 0)) for item in selections.values())
    target_budget = float(game.get("target_budget", 0))
    rounds_total = int(game.get("rounds_total", len(rounds)))
    rounds_completed = len(selections)
    is_complete = rounds_completed >= rounds_total

    return BudgetGameSubmitResponse(
        game_session_id=payload.game_session_id,
        round_number=payload.round_number,
        selected_product_id=payload.selected_product_id,
        selected_price=float(selected.get("price", 0)),
        running_total=running_total,
        remaining_budget=target_budget - running_total,
        rounds_completed=rounds_completed,
        rounds_total=rounds_total,
        is_complete=is_complete,
        is_within_budget=running_total <= target_budget,
    )


@router.post("/games/budget/complete", response_model=BudgetGameCompleteResponse)
def complete_budget_game(payload: BudgetGameCompleteRequest) -> BudgetGameCompleteResponse:
    game = _read_budget_game(payload.game_session_id)
    if not game:
        raise HTTPException(status_code=404, detail="Budget game session not found or expired")

    selections = game.get("selections", {})
    rounds_total = int(game.get("rounds_total", 0))
    if len(selections) < rounds_total:
        raise HTTPException(status_code=400, detail="Complete all rounds before finishing the challenge")

    final_total = sum(float(item.get("price", 0)) for item in selections.values())
    target_budget = float(game.get("target_budget", 0))
    is_within_budget = final_total <= target_budget
    selected_categories = {str(item.get("category_name") or "") for item in selections.values() if str(item.get("category_name") or "")}
    score = _compute_budget_game_score(final_total, target_budget, selected_categories)

    reward = None
    identity_key = f"u:{game.get('user_id')}" if game.get("user_id") is not None else f"s:{game.get('session_id', 'anonymous')}"
    if is_within_budget and not game.get("reward_claimed", False) and not _is_daily_reward_used(identity_key):
        coupon_code = _issue_loyalty_coupon(
            template_code="SPIN20",
            issued_by="BUDGET_GAME",
            issued_ref=payload.game_session_id,
            user_id=game.get("user_id"),
            session_id=game.get("session_id"),
            prefix="BUDGET20",
        ) or f"BUDGET20-{uuid4().hex[:8].upper()}"
        reward = BudgetGameReward(
            reward_type="coupon",
            reward_value="up_to_20_percent",
            coupon_code=coupon_code,
            expires_in_hours=24,
        )
        game["reward_claimed"] = True
        _mark_daily_reward_used(identity_key)
        _write_budget_game(payload.game_session_id, game)

    return BudgetGameCompleteResponse(
        game_session_id=payload.game_session_id,
        is_complete=True,
        final_total=final_total,
        target_budget=target_budget,
        is_within_budget=is_within_budget,
        score=score,
        reward=reward,
    )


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
