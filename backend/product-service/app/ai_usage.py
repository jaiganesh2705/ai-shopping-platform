"""AI usage tracking helper.

Estimates token counts and monetary cost for Vertex Gemini calls
so we can render a "My AI Cost" dashboard.

Pricing values are configurable via environment variables so we can update
them when Google Cloud pricing changes without a code rebuild.

Environment variables:
    - AI_INPUT_TOKEN_PRICE_USD_PER_1K   (default: 0.000075)
    - AI_OUTPUT_TOKEN_PRICE_USD_PER_1K  (default: 0.0003)
    - AI_TOKEN_ESTIMATION_CHARS_PER_TOKEN (default: 4)

These defaults match Gemini 1.5 Flash public pricing at time of authoring
and can be overridden per environment.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models import AiUsageLog


logger = logging.getLogger("product-service.ai-usage")


def _chars_per_token() -> int:
    try:
        return max(1, int(os.getenv("AI_TOKEN_ESTIMATION_CHARS_PER_TOKEN", "4")))
    except Exception:  # noqa: BLE001
        return 4


def _input_price_per_1k() -> float:
    try:
        return float(os.getenv("AI_INPUT_TOKEN_PRICE_USD_PER_1K", "0.000075"))
    except Exception:  # noqa: BLE001
        return 0.000075


def _output_price_per_1k() -> float:
    try:
        return float(os.getenv("AI_OUTPUT_TOKEN_PRICE_USD_PER_1K", "0.0003"))
    except Exception:  # noqa: BLE001
        return 0.0003


def estimate_tokens(text: str | None) -> int:
    if not text:
        return 0
    return max(1, len(text) // _chars_per_token())


def estimate_cost_usd(input_tokens: int, output_tokens: int) -> float:
    return round(
        (input_tokens / 1000.0) * _input_price_per_1k()
        + (output_tokens / 1000.0) * _output_price_per_1k(),
        6,
    )


def log_ai_usage(
    db: Session,
    *,
    feature: str,
    request_text: str | None,
    response_text: str | None,
    source: str,
    fallback_used: bool,
    latency_ms: float,
    user_id: Optional[int] = None,
    session_id: Optional[str] = None,
    model_name: Optional[str] = None,
    request_hash: Optional[str] = None,
) -> dict[str, Any]:
    """Persist one AI usage record and return the derived cost summary."""

    model = model_name or os.getenv("VERTEX_INTENT_MODEL", "gemini-1.5-flash")

    input_tokens = estimate_tokens(request_text)
    output_tokens = estimate_tokens(response_text)
    cost = estimate_cost_usd(input_tokens, output_tokens)

    try:
        row = AiUsageLog(
            user_id=user_id,
            session_id=session_id,
            feature=feature,
            model_name=model,
            source=source or "unknown",
            fallback_used=bool(fallback_used),
            request_size=len(request_text or ""),
            response_size=len(response_text or ""),
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            latency_ms=float(latency_ms or 0),
            estimated_cost_usd=cost,
            request_hash=request_hash,
        )
        db.add(row)
        db.commit()
    except Exception as exc:  # noqa: BLE001
        # Never let cost logging break the main AI path.
        try:
            db.rollback()
        except Exception:  # noqa: BLE001
            pass
        logger.warning("ai_usage_log_failed feature=%s error=%s", feature, exc)

    return {
        "feature": feature,
        "model_name": model,
        "source": source or "unknown",
        "fallback_used": bool(fallback_used),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "estimated_cost_usd": cost,
    }
