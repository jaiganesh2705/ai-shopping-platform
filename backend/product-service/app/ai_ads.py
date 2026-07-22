"""AI ad-copy generation with safety guardrails and deterministic fallbacks."""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Any

logger = logging.getLogger("product-service.ai-ads")

_ALLOWED_SLOTS = {"teal", "coral", "sand", "indigo", "mint", "amber"}
_UNSAFE_PATTERNS = [
    r"\b(?:hate|racist|sex|sexual|nude|kill|murder|bomb|weapon|drugs?)\b",
    r"\b(?:scam|fraud|counterfeit)\b",
]


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    text = raw_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\\s*", "", text)
        text = re.sub(r"\\s*```$", "", text)

    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("No JSON object found in model response")

    return json.loads(text[start : end + 1])


def _is_safe_text(value: str) -> bool:
    text = (value or "").strip().lower()
    if not text:
        return False
    return not any(re.search(pattern, text) for pattern in _UNSAFE_PATTERNS)


def _sanitize_url(url: str | None) -> str | None:
    if not url:
        return None
    value = str(url).strip()
    if value.startswith(("http://", "https://", "/")):
        return value
    return None


def _sanitize_card(card: dict[str, Any], idx: int) -> dict[str, Any] | None:
    title = str(card.get("title") or "").strip()
    body = str(card.get("body") or "").strip()
    search_query = str(card.get("search_query") or "").strip()

    if not title or not body:
        return None
    if not _is_safe_text(title) or not _is_safe_text(body):
        return None

    slot_raw = str(card.get("banner_slot") or "teal").strip().lower()
    slot = slot_raw if slot_raw in _ALLOWED_SLOTS else "teal"

    cta_label = str(card.get("cta_label") or "Explore").strip() or "Explore"

    return {
        "id": str(card.get("id") or f"ai-card-{idx + 1}"),
        "title": title[:80],
        "body": body[:180],
        "search_query": (search_query or "home decor")[0:120],
        "cta_label": cta_label[:24],
        "banner_slot": slot,
        "banner_image_url": _sanitize_url(card.get("banner_image_url")),
    }


def _fallback_cards(signal: dict[str, Any], include_images: bool) -> list[dict[str, Any]]:
    categories = signal.get("top_categories") or []
    picks = signal.get("product_signals") or []

    top_category = categories[0] if categories else {}
    second_category = categories[1] if len(categories) > 1 else top_category
    lead_product = picks[0] if picks else {}

    category_title = top_category.get("name") or "Home Decor"
    second_title = second_category.get("name") or "Living"
    price = lead_product.get("price")
    currency = lead_product.get("currency") or "JPY"
    money_line = (
        f"from {float(price):,.0f} {currency}" if isinstance(price, (int, float)) else "fresh picks this week"
    )

    image1 = lead_product.get("image_url") if include_images else None
    image2 = picks[1].get("image_url") if include_images and len(picks) > 1 else None
    image3 = picks[2].get("image_url") if include_images and len(picks) > 2 else None

    return [
        {
            "id": "local-shipping",
            "title": "Locally Shipped Trendy Items",
            "body": f"AI found top {category_title} looks {money_line}.",
            "search_query": f"{category_title} locally shipped",
            "cta_label": "Shop Local",
            "banner_slot": "teal",
            "banner_image_url": _sanitize_url(image1),
        },
        {
            "id": "coupon-window",
            "title": "Free Shipping Coupon",
            "body": f"Bundle from {second_title} to unlock delivery offers.",
            "search_query": f"{second_title} bundle offer",
            "cta_label": "Claim Offer",
            "banner_slot": "coral",
            "banner_image_url": _sanitize_url(image2),
        },
        {
            "id": "seasonal-offer",
            "title": "Up To 80% Off",
            "body": "Explore AI-ranked picks tuned to your current style signals.",
            "search_query": "home decor sale trending",
            "cta_label": "See Deals",
            "banner_slot": "sand",
            "banner_image_url": _sanitize_url(image3),
        },
    ]


def _call_vertex_ads(signal: dict[str, Any], limit: int, include_images: bool) -> list[dict[str, Any]]:
    project = os.getenv("VERTEX_PROJECT_ID") or os.getenv("GOOGLE_CLOUD_PROJECT")
    location = os.getenv("VERTEX_LOCATION") or os.getenv("GOOGLE_CLOUD_LOCATION") or "us-central1"
    model_name = os.getenv("VERTEX_AD_MODEL", os.getenv("VERTEX_INTENT_MODEL", "gemini-1.5-flash"))

    if not project:
        raise RuntimeError("Missing VERTEX_PROJECT_ID or GOOGLE_CLOUD_PROJECT")

    import vertexai
    from vertexai.generative_models import GenerativeModel

    vertexai.init(project=project, location=location)
    model = GenerativeModel(model_name)

    prompt = f"""
You are writing short ecommerce announcement cards for a home decor store.
Return ONLY valid JSON with this schema:
{{
  "announcements": [
    {{
      "id": "kebab-case-id",
      "title": "max 8 words",
      "body": "max 20 words",
      "search_query": "query to open search results",
      "cta_label": "1-2 words",
      "banner_slot": "teal|coral|sand|indigo|mint|amber",
      "banner_image_url": "optional absolute URL or empty string"
    }}
  ]
}}

Rules:
- Produce exactly {limit} announcement objects.
- Keep language safe and family-friendly.
- Do not use harmful, hateful, sexual, violent, or medical claims.
- Use signals naturally, avoid fabricating impossible guarantees.
- banner_image_url may be empty.
- Return JSON only, no markdown or explanation.

Signal payload:
{json.dumps(signal, ensure_ascii=True)}

Image policy:
- include_images={str(include_images).lower()}.
- If false, set banner_image_url to empty string.
""".strip()

    response = model.generate_content(prompt)
    response_text = getattr(response, "text", "") or ""
    if not response_text:
        raise RuntimeError("Empty model response")

    payload = _extract_json_object(response_text)
    cards = payload.get("announcements")
    if not isinstance(cards, list):
        raise ValueError("Invalid announcements payload")
    return cards


def generate_home_ads(signal: dict[str, Any], limit: int = 3, include_images: bool = True) -> tuple[list[dict[str, Any]], str, bool]:
    """
    Generate safe home announcement cards.

    Returns:
        tuple(cards, source, fallback_used)
    """
    normalized_limit = max(1, min(6, int(limit)))

    try:
        ai_cards = _call_vertex_ads(signal=signal, limit=normalized_limit, include_images=include_images)
        sanitized: list[dict[str, Any]] = []
        for idx, card in enumerate(ai_cards[:normalized_limit]):
            cleaned = _sanitize_card(card, idx)
            if cleaned:
                if not include_images:
                    cleaned["banner_image_url"] = None
                sanitized.append(cleaned)

        if len(sanitized) >= normalized_limit:
            return sanitized, "gemini", False

        logger.warning("AI ads had insufficient safe cards; using fallback templates")
    except Exception as exc:  # noqa: BLE001
        logger.warning("AI ads generation fallback activated: %s", exc)

    fallback = _fallback_cards(signal=signal, include_images=include_images)[:normalized_limit]
    return fallback, "fallback", True
