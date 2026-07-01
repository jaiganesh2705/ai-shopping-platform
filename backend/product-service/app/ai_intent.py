"""AI intent extraction with Vertex Gemini and deterministic fallback parser."""

import json
import logging
import os
import re
from typing import Any

logger = logging.getLogger("product-service.ai-intent")

INTENT_KEYWORD_RULES: dict[str, dict[str, Any]] = {
    "move_out": {
        "keywords": ["move", "moving", "relocate", "shift house", "new home", "move out"],
        "categories": ["packing", "storage", "home_essentials"],
        "seed_keywords": ["boxes", "moving tape", "organizer", "storage bin"],
    },
    "wfh_setup": {
        "keywords": ["work from home", "wfh", "home office", "office setup", "desk setup"],
        "categories": ["office_furniture", "lighting", "organization"],
        "seed_keywords": ["desk", "chair", "lamp", "organizer"],
    },
    "guest_preparation": {
        "keywords": ["guest", "visitors", "hosting", "friends coming", "family coming"],
        "categories": ["bedding", "kitchen", "cleaning"],
        "seed_keywords": ["bedsheet", "pillow", "dinner set", "cleaning kit"],
    },
    "new_baby": {
        "keywords": ["baby", "newborn", "infant", "nursery"],
        "categories": ["baby_care", "storage", "bedding"],
        "seed_keywords": ["baby blanket", "baby storage", "baby essentials"],
    },
    "festival_prep": {
        "keywords": ["festival", "celebration", "party", "decor"],
        "categories": ["decor", "kitchen", "cleaning"],
        "seed_keywords": ["lights", "decor", "serving set", "cleaning supplies"],
    },
}

ALLOWED_PRICE_HINTS = {"budget", "mid", "premium", "unspecified"}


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


def _normalize_items(items: Any) -> list[str]:
    if not isinstance(items, list):
        return []

    normalized: list[str] = []
    seen: set[str] = set()
    for item in items:
        if not isinstance(item, str):
            continue
        value = item.strip().lower()
        if not value or value in seen:
            continue
        seen.add(value)
        normalized.append(value)
    return normalized


def _normalize_payload(payload: dict[str, Any]) -> dict[str, Any]:
    intent = str(payload.get("intent") or "general_search").strip().lower() or "general_search"
    categories = _normalize_items(payload.get("categories"))
    keywords = _normalize_items(payload.get("keywords"))

    price_hint = str(payload.get("price_hint") or "unspecified").strip().lower()
    if price_hint not in ALLOWED_PRICE_HINTS:
        price_hint = "unspecified"

    return {
        "intent": intent,
        "categories": categories,
        "keywords": keywords,
        "price_hint": price_hint,
    }


def _infer_price_hint(query_text: str) -> str:
    q = query_text.lower()
    if any(token in q for token in ["cheap", "budget", "low cost", "affordable", "under"]):
        return "budget"
    if any(token in q for token in ["premium", "luxury", "high end"]):
        return "premium"
    if any(token in q for token in ["mid", "moderate", "decent"]):
        return "mid"
    return "unspecified"


def _fallback_parse_intent(query_text: str) -> dict[str, Any]:
    query_lower = query_text.lower()
    detected_intent = "general_search"
    categories: list[str] = []
    seed_keywords: list[str] = []

    for intent, definition in INTENT_KEYWORD_RULES.items():
        if any(kw in query_lower for kw in definition["keywords"]):
            detected_intent = intent
            categories = list(definition["categories"])
            seed_keywords = list(definition["seed_keywords"])
            break

    extracted_keywords = [
        token.strip().lower()
        for token in re.split(r"[^a-zA-Z0-9]+", query_text)
        if token.strip() and len(token.strip()) >= 3
    ]
    extracted_keywords = list(dict.fromkeys(extracted_keywords))[:8]

    return {
        "intent": detected_intent,
        "categories": categories,
        "keywords": list(dict.fromkeys(seed_keywords + extracted_keywords))[:12],
        "price_hint": _infer_price_hint(query_text),
    }


def _call_vertex_gemini(query_text: str) -> dict[str, Any]:
    project = os.getenv("VERTEX_PROJECT_ID") or os.getenv("GOOGLE_CLOUD_PROJECT")
    location = os.getenv("VERTEX_LOCATION") or os.getenv("GOOGLE_CLOUD_LOCATION") or "us-central1"
    model_name = os.getenv("VERTEX_INTENT_MODEL", "gemini-1.5-flash")

    if not project:
        raise RuntimeError("Missing VERTEX_PROJECT_ID or GOOGLE_CLOUD_PROJECT")

    # Import inside function so local dev can still run fallback if dependency is absent.
    import vertexai
    from vertexai.generative_models import GenerativeModel

    vertexai.init(project=project, location=location)
    model = GenerativeModel(model_name)

    prompt = f"""
You are an intent extraction service for e-commerce search.
Return ONLY valid JSON with this exact schema:
{{
  "intent": "snake_case_intent",
  "categories": ["category1", "category2"],
  "keywords": ["keyword1", "keyword2"],
  "price_hint": "budget|mid|premium|unspecified"
}}

Rules:
- Always output all keys.
- Keep intent concise in snake_case.
- categories and keywords must be arrays of lowercase strings.
- If unknown, use intent=general_search and empty arrays.
- Do not include explanation or markdown.

User query: {query_text}
""".strip()

    response = model.generate_content(prompt)
    if not response:
        raise RuntimeError("Empty model response")

    response_text = getattr(response, "text", "") or ""
    if not response_text:
        raise RuntimeError("Model response text is empty")

    return _extract_json_object(response_text)


def extract_search_intent(query_text: str) -> tuple[dict[str, Any], str, bool]:
    """
    Extract normalized search intent using Vertex Gemini with fallback parser.

    Returns:
        tuple(payload, source, fallback_used)
    """
    fallback_payload = _normalize_payload(_fallback_parse_intent(query_text))

    try:
        model_payload = _call_vertex_gemini(query_text)
        normalized = _normalize_payload(model_payload)

        # Guard against degenerate model output by ensuring at least intent exists.
        if not normalized.get("intent"):
            raise ValueError("Normalized intent is empty")

        return normalized, "gemini", False
    except Exception as exc:  # noqa: BLE001
        logger.warning("AI intent extraction fallback activated: %s", exc)
        return fallback_payload, "fallback", True
