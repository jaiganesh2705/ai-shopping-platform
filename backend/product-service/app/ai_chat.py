"""
AI Shopping Concierge
=====================

Gemini-driven conversational assistant. Unlike the intent extractor (which
returns a JSON payload), this module maintains conversation state and decides:

1. What natural-language reply to give the shopper.
2. Which quick-reply chips to surface next.
3. Whether the intent is now concrete enough to run a product search.
4. What filters (budget, style, categories) to apply to that search.

The heavy lift is done by Gemini with a structured-JSON system prompt.
A deterministic fallback keeps the concierge usable when Vertex AI is
unavailable — the fallback still does intent detection and simple
category / budget slotting.
"""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Any

from app.ai_intent import _extract_json_object, _fallback_parse_intent, _normalize_payload

logger = logging.getLogger("product-service.ai-chat")


# ---------------------------------------------------------------------------
# System prompt — the assistant personality
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT = """
You are "HomeDeco AI", a warm, concise shopping concierge for a home
furniture / decor / lifestyle marketplace. You help shoppers find the
right products for real-life scenarios (moving out, working from home,
hosting guests, festival prep, new baby, redecorating, gifting, etc.).

Your job on every turn:
1. Read the running conversation and understand the shopper's underlying
   need — not just the surface keywords.
2. If you have enough clarity (category + rough budget OR a specific
   product type), signal that a product search should run.
3. If you need one more piece of information (budget, style, room, urgency),
   ask ONE crisp question and offer quick-reply chips.
4. Never ask more than TWO clarifying questions in a row — after that, run
   a search with reasonable defaults.
5. Speak like a friendly human. 1-2 short sentences per reply. No emojis
   unless the user uses them first. No markdown.
6. If the user asks something totally off-topic (weather, news), politely
   pivot back to shopping in one sentence.

Return ONLY valid JSON with this exact schema:
{
  "reply": "short natural-language response, max 2 sentences",
  "chips": [
    {"id": "unique_id", "label": "Display label", "kind": "category|budget|style|action|clarify"}
  ],
  "ready_to_search": true|false,
  "intent": "snake_case_intent or null",
  "search_query": "concise search string for the product catalogue, or null",
  "filters": {
    "min_price": number or null,
    "max_price": number or null,
    "categories": ["category name", ...],
    "style": "string or null"
  },
  "follow_up": "one-line teaser shown after products, or null"
}

Rules:
- chips: 3 to 6 items when asking a question; 2 to 4 action chips when
  showing results (e.g. "See all results", "Cheaper options",
  "Different style", "Start over"). Empty array if none needed.
- ready_to_search=true only when you have a clear search_query.
- filters: use JPY numbers (Japanese Yen). If user says "under 10k" set
  max_price=10000. If unspecified leave null.
- Do not invent product names. The catalogue search will decide what to
  show.
- Always output valid JSON. No prose outside the JSON.
"""


# ---------------------------------------------------------------------------
# Gemini call
# ---------------------------------------------------------------------------

def _call_vertex_chat(message: str, history: list[dict[str, str]], context: dict[str, Any]) -> dict[str, Any]:
    project = os.getenv("VERTEX_PROJECT_ID") or os.getenv("GOOGLE_CLOUD_PROJECT")
    location = os.getenv("VERTEX_LOCATION") or os.getenv("GOOGLE_CLOUD_LOCATION") or "us-central1"
    model_name = os.getenv("VERTEX_CHAT_MODEL", os.getenv("VERTEX_INTENT_MODEL", "gemini-1.5-flash"))

    if not project:
        raise RuntimeError("Missing VERTEX_PROJECT_ID or GOOGLE_CLOUD_PROJECT")

    import vertexai
    from vertexai.generative_models import GenerativeModel

    vertexai.init(project=project, location=location)
    model = GenerativeModel(model_name)

    # Render history into a plain text transcript. Keeping it text-only is
    # cheaper and avoids provider-specific role formatting quirks.
    transcript_lines = []
    for turn in history[-10:]:
        role = "Shopper" if turn.get("role") == "user" else "Assistant"
        content = str(turn.get("content", "")).strip()
        if content:
            transcript_lines.append(f"{role}: {content}")
    transcript_lines.append(f"Shopper: {message.strip()}")
    transcript = "\n".join(transcript_lines)

    context_json = json.dumps(context or {}, ensure_ascii=False)

    prompt = f"""{_SYSTEM_PROMPT}

Persistent context (filters chosen earlier by the shopper):
{context_json}

Conversation so far:
{transcript}

Respond with JSON now.""".strip()

    response = model.generate_content(prompt)
    text = getattr(response, "text", "") or ""
    if not text.strip():
        raise RuntimeError("Empty chat model response")

    return _extract_json_object(text)


# ---------------------------------------------------------------------------
# Deterministic fallback
# ---------------------------------------------------------------------------

_BUDGET_PATTERNS = [
    (re.compile(r"under\s*(?:¥|jpy|yen)?\s*(\d[\d,]*)\s*k?", re.I), "max"),
    (re.compile(r"below\s*(?:¥|jpy|yen)?\s*(\d[\d,]*)\s*k?", re.I), "max"),
    (re.compile(r"less\s*than\s*(?:¥|jpy|yen)?\s*(\d[\d,]*)\s*k?", re.I), "max"),
    (re.compile(r"over\s*(?:¥|jpy|yen)?\s*(\d[\d,]*)\s*k?", re.I), "min"),
    (re.compile(r"more\s*than\s*(?:¥|jpy|yen)?\s*(\d[\d,]*)\s*k?", re.I), "min"),
    (re.compile(r"(\d[\d,]*)\s*k?\s*(?:-|to)\s*(\d[\d,]*)\s*k?", re.I), "range"),
]


def _parse_budget(text: str) -> dict[str, float]:
    lowered = text.lower()

    for pattern, kind in _BUDGET_PATTERNS:
        m = pattern.search(lowered)
        if not m:
            continue
        try:
            if kind == "range":
                lo = float(m.group(1).replace(",", ""))
                hi = float(m.group(2).replace(",", ""))
                if "k" in m.group(0):
                    lo *= 1000
                    hi *= 1000
                return {"min_price": min(lo, hi), "max_price": max(lo, hi)}

            val = float(m.group(1).replace(",", ""))
            if "k" in m.group(0):
                val *= 1000
            return {"max_price": val} if kind == "max" else {"min_price": val}
        except (ValueError, IndexError):
            continue

    return {}


_SCENARIO_CHIPS = [
    {"id": "move_out", "label": "Moving out", "kind": "scenario"},
    {"id": "wfh_setup", "label": "Home office setup", "kind": "scenario"},
    {"id": "guest_preparation", "label": "Hosting guests", "kind": "scenario"},
    {"id": "festival_prep", "label": "Festival decor", "kind": "scenario"},
    {"id": "new_baby", "label": "New baby essentials", "kind": "scenario"},
    {"id": "browse", "label": "Just browsing", "kind": "action"},
]


def _fallback_chat(message: str, history: list[dict[str, str]], context: dict[str, Any]) -> dict[str, Any]:
    """Rule-based fallback when Gemini is unavailable."""
    turn_count = sum(1 for h in history if h.get("role") == "user") + 1
    is_first_turn = turn_count == 1 and not context

    if is_first_turn and len(message.split()) < 3:
        return {
            "reply": "Hi! I'm your HomeDeco AI concierge. What are you shopping for today?",
            "chips": _SCENARIO_CHIPS,
            "ready_to_search": False,
            "intent": None,
            "search_query": None,
            "filters": {},
            "follow_up": None,
        }

    # Detect intent via the existing fallback parser.
    payload = _normalize_payload(_fallback_parse_intent(message))
    intent = payload.get("intent") or "general_search"
    keywords = payload.get("keywords") or []

    # Merge parsed budget with any pre-existing context.
    detected_budget = _parse_budget(message)
    filters: dict[str, Any] = dict(context.get("filters") or {})
    filters.update(detected_budget)

    # Decide whether we have enough context to search.
    has_budget = "min_price" in filters or "max_price" in filters
    has_category = bool(payload.get("categories")) or bool(keywords)

    # If shopper has already answered one clarifying question, just search.
    ready = has_category and (has_budget or turn_count >= 2)

    if ready:
        query_parts = [message] + [str(k) for k in keywords[:3]]
        return {
            "reply": "Let me find the best matches for you.",
            "chips": [
                {"id": "see_all", "label": "See all results", "kind": "action"},
                {"id": "cheaper", "label": "Cheaper options", "kind": "action"},
                {"id": "different_style", "label": "Different style", "kind": "action"},
                {"id": "start_over", "label": "Start over", "kind": "action"},
            ],
            "ready_to_search": True,
            "intent": intent,
            "search_query": " ".join(query_parts).strip(),
            "filters": filters,
            "follow_up": "Want to refine further?",
        }

    # Otherwise ask a budget question.
    return {
        "reply": "Got it. Any rough budget in mind? It helps me pick the best fit.",
        "chips": [
            {"id": "b1", "label": "Under ¥10,000", "kind": "budget"},
            {"id": "b2", "label": "¥10,000 – ¥30,000", "kind": "budget"},
            {"id": "b3", "label": "¥30,000 – ¥80,000", "kind": "budget"},
            {"id": "b4", "label": "No limit", "kind": "budget"},
        ],
        "ready_to_search": False,
        "intent": intent,
        "search_query": None,
        "filters": filters,
        "follow_up": None,
    }


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def _sanitize_llm_output(raw: dict[str, Any]) -> dict[str, Any]:
    """Guarantee the LLM output matches our schema even if it drifts."""
    reply = str(raw.get("reply") or "How can I help you shop today?").strip()

    chips_raw = raw.get("chips") or []
    chips: list[dict[str, str]] = []
    for c in chips_raw[:8]:
        if not isinstance(c, dict):
            continue
        cid = str(c.get("id") or c.get("label") or "").strip()
        label = str(c.get("label") or c.get("id") or "").strip()
        kind = str(c.get("kind") or "clarify").strip().lower()
        if not cid or not label:
            continue
        if kind not in {"scenario", "category", "budget", "style", "action", "clarify"}:
            kind = "clarify"
        chips.append({"id": cid, "label": label, "kind": kind})

    ready_to_search = bool(raw.get("ready_to_search"))
    intent = raw.get("intent")
    intent = str(intent).strip() if intent else None
    search_query = raw.get("search_query")
    search_query = str(search_query).strip() if search_query else None

    filters_raw = raw.get("filters") or {}
    filters: dict[str, Any] = {}
    if isinstance(filters_raw, dict):
        for key in ("min_price", "max_price"):
            v = filters_raw.get(key)
            if isinstance(v, (int, float)) and v > 0:
                filters[key] = float(v)
        cats = filters_raw.get("categories")
        if isinstance(cats, list):
            clean = [str(c).strip() for c in cats if str(c).strip()]
            if clean:
                filters["categories"] = clean[:6]
        style = filters_raw.get("style")
        if style:
            filters["style"] = str(style).strip()

    follow_up = raw.get("follow_up")
    follow_up = str(follow_up).strip() if follow_up else None

    return {
        "reply": reply,
        "chips": chips,
        "ready_to_search": ready_to_search and bool(search_query),
        "intent": intent,
        "search_query": search_query if ready_to_search else None,
        "filters": filters,
        "follow_up": follow_up,
    }


def run_concierge_turn(
    *,
    message: str,
    history: list[dict[str, str]] | None = None,
    context: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], str, bool]:
    """
    Run one turn of the shopping concierge.

    Returns (payload, source, fallback_used).
    """
    history = history or []
    context = context or {}

    try:
        raw = _call_vertex_chat(message, history, context)
        sanitized = _sanitize_llm_output(raw)
        # Guard against degenerate Gemini output.
        if not sanitized["reply"]:
            raise ValueError("Empty reply from chat model")
        return sanitized, "gemini", False
    except Exception as exc:  # noqa: BLE001
        logger.warning("AI concierge fallback activated: %s", exc)
        raw = _fallback_chat(message, history, context)
        return _sanitize_llm_output(raw), "fallback", True
