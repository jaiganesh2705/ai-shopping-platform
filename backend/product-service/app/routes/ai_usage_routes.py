"""AI cost and usage summary endpoints."""

from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AiUsageLog


logger = logging.getLogger("product-service.ai-cost")
router = APIRouter(prefix="/api/v1/ai/usage", tags=["ai-usage"])


def _safe_float_env(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except Exception:  # noqa: BLE001
        logger.warning("Invalid float env for %s=%r. Using default=%s", name, raw, default)
        return default


def _rows_to_daily(rows: list[Any]) -> list[dict[str, Any]]:
    daily: list[dict[str, Any]] = []
    for row in rows:
        daily.append(
            {
                "date": row.day.isoformat() if hasattr(row.day, "isoformat") else str(row.day),
                "calls": int(row.calls or 0),
                "gemini_calls": int(row.gemini_calls or 0),
                "fallback_calls": int(row.fallback_calls or 0),
                "input_tokens": int(row.input_tokens or 0),
                "output_tokens": int(row.output_tokens or 0),
                "estimated_cost_usd": round(float(row.estimated_cost_usd or 0), 6),
            }
        )
    return daily


@router.get("/summary")
def get_ai_usage_summary(
    days: int = Query(default=14, ge=1, le=90),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return per-day and per-feature AI usage totals for the last N days."""

    since = datetime.now(timezone.utc) - timedelta(days=days)

    try:
        day_bucket = func.date(AiUsageLog.created_at).label("day")
        daily_rows = (
            db.query(
                day_bucket,
                func.count(AiUsageLog.id).label("calls"),
                func.sum(case((AiUsageLog.source == "gemini", 1), else_=0)).label("gemini_calls"),
                func.sum(case((AiUsageLog.fallback_used.is_(True), 1), else_=0)).label("fallback_calls"),
                func.sum(AiUsageLog.input_tokens).label("input_tokens"),
                func.sum(AiUsageLog.output_tokens).label("output_tokens"),
                func.sum(AiUsageLog.estimated_cost_usd).label("estimated_cost_usd"),
            )
            .filter(AiUsageLog.created_at >= since)
            .group_by(day_bucket)
            .order_by(day_bucket.asc())
            .all()
        )

        feature_rows = (
            db.query(
                AiUsageLog.feature,
                func.count(AiUsageLog.id).label("calls"),
                func.sum(AiUsageLog.input_tokens).label("input_tokens"),
                func.sum(AiUsageLog.output_tokens).label("output_tokens"),
                func.sum(AiUsageLog.estimated_cost_usd).label("estimated_cost_usd"),
            )
            .filter(AiUsageLog.created_at >= since)
            .group_by(AiUsageLog.feature)
            .order_by(func.sum(AiUsageLog.estimated_cost_usd).desc())
            .all()
        )

        totals = (
            db.query(
                func.count(AiUsageLog.id).label("total_calls"),
                func.sum(AiUsageLog.input_tokens).label("input_tokens"),
                func.sum(AiUsageLog.output_tokens).label("output_tokens"),
                func.sum(AiUsageLog.estimated_cost_usd).label("estimated_cost_usd"),
            )
            .filter(AiUsageLog.created_at >= since)
            .first()
        )
    except Exception as exc:  # noqa: BLE001
        # Keep UI functional even if ai_usage_logs table is missing or query fails.
        logger.exception("ai_usage_summary_query_failed days=%s error=%s", days, exc)
        daily_rows = []
        feature_rows = []
        totals = None

    return {
        "version": "v1",
        "range_days": days,
        "since": since.isoformat(),
        "model_hint": os.getenv("VERTEX_INTENT_MODEL", "gemini-1.5-flash"),
        "totals": {
            "total_calls": int((totals.total_calls if totals else 0) or 0),
            "input_tokens": int((totals.input_tokens if totals else 0) or 0),
            "output_tokens": int((totals.output_tokens if totals else 0) or 0),
            "estimated_cost_usd": round(float((totals.estimated_cost_usd if totals else 0) or 0), 6),
        },
        "daily": _rows_to_daily(daily_rows),
        "by_feature": [
            {
                "feature": row.feature,
                "calls": int(row.calls or 0),
                "input_tokens": int(row.input_tokens or 0),
                "output_tokens": int(row.output_tokens or 0),
                "estimated_cost_usd": round(float(row.estimated_cost_usd or 0), 6),
            }
            for row in feature_rows
        ],
        "pricing": {
            "input_price_usd_per_1k": _safe_float_env("AI_INPUT_TOKEN_PRICE_USD_PER_1K", 0.000075),
            "output_price_usd_per_1k": _safe_float_env("AI_OUTPUT_TOKEN_PRICE_USD_PER_1K", 0.0003),
        },
    }
