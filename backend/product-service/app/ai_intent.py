"""AI intent extraction with Vertex Gemini and deterministic fallback parser."""

import json
import logging
import os
import re
import hashlib
import colorsys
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
        # Strip markdown code fences (```json ... ``` or ``` ... ```).
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)

    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("No JSON object found in model response")

    candidate = text[start : end + 1]

    # First attempt: strict parse.
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        pass

    # Second attempt: repair common Gemini malformations before parsing again.
    # Gemini frequently returns SVG / long text values with raw newlines, tabs,
    # or carriage returns inside string values — invalid in strict JSON. Also,
    # trailing commas before ] or } sometimes appear. Escape control chars
    # only inside string literals so we don't break structural JSON tokens.
    repaired = _repair_json_string_literals(candidate)
    repaired = re.sub(r",(\s*[}\]])", r"\1", repaired)
    return json.loads(repaired)


def _repair_json_string_literals(text: str) -> str:
    """Escape raw newlines / tabs / carriage returns inside JSON string values.

    Walks the text tracking whether we're inside a JSON string (respecting
    backslash escapes). When inside a string, converts \n, \r, \t characters
    into their escape sequences so `json.loads` accepts them.
    """
    out: list[str] = []
    in_string = False
    escaped = False
    for ch in text:
        if in_string:
            if escaped:
                out.append(ch)
                escaped = False
                continue
            if ch == "\\":
                out.append(ch)
                escaped = True
                continue
            if ch == '"':
                out.append(ch)
                in_string = False
                continue
            if ch == "\n":
                out.append("\\n")
                continue
            if ch == "\r":
                out.append("\\r")
                continue
            if ch == "\t":
                out.append("\\t")
                continue
            out.append(ch)
        else:
            out.append(ch)
            if ch == '"':
                in_string = True
    return "".join(out)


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


# ============================================================================
# AI Theme Palette Generation
# ============================================================================

_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _is_valid_hex(value: str) -> bool:
    return bool(_HEX_RE.match(str(value).strip()))


def _palette_to_css_vars(p: dict[str, str]) -> dict[str, str]:
    """Map Gemini raw palette keys to frontend CSS custom property names."""
    primary = p.get("primary", "#0058a3")
    primary_light = p.get("primary_light", "#00a8ff")
    page_bg = p.get("page_bg", "#f5f5f5")
    header_start = p.get("header_bg_start", "#ffffff")
    header_end = p.get("header_bg_end", "#ffffff")
    nav_start = p.get("nav_bg_start", "#0058a3")
    nav_end = p.get("nav_bg_end", "#004080")
    header_text = p.get("header_text", "#111111")
    badge_start = p.get("reco_badge_bg_start", "#ffe9d9")
    badge_end = p.get("reco_badge_bg_end", "#ffd0a8")

    return {
        "--tm-primary":              primary,
        "--tm-primary-light":        primary_light,
        "--tm-page-bg":              page_bg,
        "--tm-header-bg":            f"linear-gradient(180deg,{header_start} 0%,{header_end} 100%)",
        "--tm-header-shadow":        f"0 4px 20px {primary}44",
        "--tm-header-text":          header_text,
        "--tm-header-icon-color":    primary_light,
        "--tm-nav-bar-bg":           f"linear-gradient(180deg,{nav_start} 0%,{nav_end} 100%)",
        "--tm-nav-btn-color":        p.get("nav_text", "#ffffff"),
        "--tm-nav-stripe":           primary,
        "--tm-btn-text":             "#ffffff",
        "--tm-logo-from":            p.get("logo_from", "#496f67"),
        "--tm-logo-to":              p.get("logo_to", "#31556d"),
        "--tm-search-bg":            "rgba(255,255,255,0.2)",
        "--tm-search-border":        f"{primary}55",
        "--tm-search-text":          header_text,
        "--tm-search-placeholder":   f"{header_text}88",
        "--tm-search-glow-focus":    f"0 0 0 4px {primary_light}44,0 10px 24px {primary}44",
        "--tm-section-title":        p.get("section_title", "#111111"),
        "--tm-category-text":        p.get("section_title", "#111111"),
        "--tm-category-subtext":     primary,
        "--tm-secondary-text":       p.get("section_title", "#464646"),
        "--tm-reel-container-bg":    f"linear-gradient(145deg,rgba(255,255,255,0.95),{page_bg})",
        "--tm-reel-container-border": f"{primary}28",
        "--tm-reel-btn-bg":          f"radial-gradient(circle at 30% 30%,#ffffff,{page_bg} 75%)",
        "--tm-reel-btn-border":      f"{primary}22",
        "--tm-reel-btn-color":       p.get("section_title", "#0f3e68"),
        "--tm-reel-hover-border":    f"{primary}60",
        "--tm-reel-hover-color":     primary_light,
        "--tm-price-color":          p.get("price_color", "#f04400"),
        "--tm-reco-badge-bg":        f"linear-gradient(120deg,{badge_start},{badge_end})",
        "--tm-reco-badge-fg":        p.get("reco_badge_text", "#6b2a00"),
        "--tm-footer-bg":            p.get("footer_bg", "#f0f4fa"),
        "--tm-footer-text":          p.get("footer_text", "#111111"),
    }


def _hsv_to_hex(h: float, s: float, v: float) -> str:
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, max(0.0, min(1.0, s)), max(0.0, min(1.0, v)))
    return f"#{int(r * 255):02x}{int(g * 255):02x}{int(b * 255):02x}"


def _hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.strip().lstrip("#")
    if len(value) != 6:
        return (0, 0, 0)
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def _best_text_color(bg_hex: str) -> str:
    r, g, b = _hex_to_rgb(bg_hex)
    # Perceived brightness heuristic.
    brightness = (r * 299 + g * 587 + b * 114) / 1000
    return "#111111" if brightness > 150 else "#ffffff"


def _build_fallback_theme_palette(description: str) -> tuple[str, dict[str, str]]:
    seed = int(hashlib.sha256(description.strip().lower().encode("utf-8")).hexdigest()[:8], 16)
    base_h = (seed % 360) / 360.0

    primary = _hsv_to_hex(base_h, 0.72, 0.66)
    primary_light = _hsv_to_hex(base_h, 0.62, 0.86)
    page_bg = _hsv_to_hex(base_h, 0.08, 0.98)
    header_bg_start = _hsv_to_hex(base_h, 0.12, 0.96)
    header_bg_end = _hsv_to_hex(base_h, 0.10, 0.92)
    nav_bg_start = _hsv_to_hex(base_h, 0.74, 0.54)
    nav_bg_end = _hsv_to_hex(base_h, 0.78, 0.44)
    accent_h = (base_h + 0.08) % 1.0
    price_color = _hsv_to_hex(accent_h, 0.86, 0.88)

    raw = {
        "theme_name": description,
        "primary": primary,
        "primary_light": primary_light,
        "page_bg": page_bg,
        "header_bg_start": header_bg_start,
        "header_bg_end": header_bg_end,
        "header_text": _best_text_color(header_bg_start),
        "nav_bg_start": nav_bg_start,
        "nav_bg_end": nav_bg_end,
        "nav_text": _best_text_color(nav_bg_start),
        "section_title": _hsv_to_hex(base_h, 0.56, 0.30),
        "price_color": price_color,
        "reco_badge_bg_start": _hsv_to_hex(base_h, 0.22, 0.99),
        "reco_badge_bg_end": _hsv_to_hex(base_h, 0.28, 0.94),
        "reco_badge_text": _hsv_to_hex(base_h, 0.50, 0.33),
        "footer_bg": _hsv_to_hex(base_h, 0.10, 0.94),
        "footer_text": _hsv_to_hex(base_h, 0.42, 0.28),
        "logo_from": _hsv_to_hex(base_h, 0.50, 0.45),
        "logo_to": _hsv_to_hex((base_h + 0.03) % 1.0, 0.62, 0.38),
    }

    return description.strip()[:60] or "Custom Theme", _palette_to_css_vars(raw)


def _call_vertex_gemini_theme(description: str) -> dict[str, str]:
    project = os.getenv("VERTEX_PROJECT_ID") or os.getenv("GOOGLE_CLOUD_PROJECT")
    location = os.getenv("VERTEX_LOCATION") or os.getenv("GOOGLE_CLOUD_LOCATION") or "us-central1"
    model_name = os.getenv("VERTEX_INTENT_MODEL", "gemini-1.5-flash")

    if not project:
        raise RuntimeError("Missing VERTEX_PROJECT_ID or GOOGLE_CLOUD_PROJECT")

    import vertexai
    from vertexai.generative_models import GenerativeModel

    vertexai.init(project=project, location=location)
    model = GenerativeModel(model_name)

    prompt = f"""You are a professional UI/UX color palette designer.
Generate a vibrant, cohesive color palette for the e-commerce theme: "{description}"

Return ONLY valid JSON with exactly these keys (all values must be valid 6-digit hex codes like #1a7340):
{{
  "theme_name": "Short display name max 30 chars",
  "primary": "#hexcode",
  "primary_light": "#hexcode",
  "page_bg": "#hexcode",
  "header_bg_start": "#hexcode",
  "header_bg_end": "#hexcode",
  "header_text": "#hexcode",
  "nav_bg_start": "#hexcode",
  "nav_bg_end": "#hexcode",
  "nav_text": "#hexcode",
  "section_title": "#hexcode",
  "price_color": "#hexcode",
  "reco_badge_bg_start": "#hexcode",
  "reco_badge_bg_end": "#hexcode",
  "reco_badge_text": "#hexcode",
  "footer_bg": "#hexcode",
  "footer_text": "#hexcode",
  "logo_from": "#hexcode",
  "logo_to": "#hexcode"
}}

Rules: header_text must contrast strongly with header_bg_start. page_bg must be very light. nav_text must be readable on nav_bg_start. Return ONLY the JSON object, no markdown, no explanation."""

    timeout_sec = max(5, int(os.getenv("VERTEX_AI_TIMEOUT_SECONDS", "20")))
    try:
        response = model.generate_content(prompt, request_options={"timeout": timeout_sec})
    except TypeError:
        # Older Vertex SDKs may not accept request_options.
        response = model.generate_content(prompt)
    response_text = getattr(response, "text", "") or ""
    if not response_text:
        raise RuntimeError("Empty model response")
    return _extract_json_object(response_text)


def generate_theme_palette(description: str) -> tuple[str, dict[str, str], str, bool]:
    """
    Generate a UI color palette from a theme description using Vertex Gemini.

    Returns:
        tuple(theme_name, css_vars_dict, source, fallback_used)
    """
    try:
        raw = _call_vertex_gemini_theme(description)

        required = ("primary", "primary_light", "page_bg", "header_bg_start", "header_bg_end", "header_text")
        for key in required:
            if not _is_valid_hex(raw.get(key, "")):
                raise ValueError(f"Invalid hex for {key}: {raw.get(key)!r}")

        theme_name = str(raw.get("theme_name", description)).strip()[:60]
        css_vars = _palette_to_css_vars(raw)
        logger.info("theme_generation source=gemini description=%s theme_name=%s", description[:80], theme_name)
        return theme_name, css_vars, "gemini", False

    except Exception as exc:  # noqa: BLE001
        logger.warning("AI theme generation fallback: %s", exc)
        theme_name, fallback_palette = _build_fallback_theme_palette(description)
        return theme_name, fallback_palette, "fallback", True


# ============================================================================
# AI Mascot Sticker Generation
# ============================================================================

_MASCOT_FALLBACKS: dict[str, tuple[str, str, str, str]] = {
    "panda":    ("🐼", "Po the Panda",    "There is no secret ingredient!",  "#2d5a1b"),
    "ronaldo":  ("⚽", "CR7",              "Your dedication is your destiny!", "#d4af37"),
    "football": ("⚽", "Football Mascot",  "GOOOAL!",                          "#1a7340"),
    "soccer":   ("⚽", "Soccer Star",      "Kick it!",                         "#1a7340"),
    "lion":     ("🦁", "Lion King",        "Remember who you are.",            "#c8860a"),
    "tiger":    ("🐯", "Tiger",            "Rawr!",                            "#e65c00"),
    "sofa":     ("🛋️", "Sofa King",        "Sit back, relax, shop!",           "#8b4513"),
    "bed":      ("🛏️", "Sleep Master",     "Dream big, sleep bigger.",         "#4a90d9"),
    "chair":    ("🪑", "Chair Champion",   "Take a seat!",                     "#6b4423"),
    "ninja":    ("🥷", "Shadow Ninja",     "Swift as the wind!",               "#1a1a2e"),
}


def _build_fallback_svg(accent_color: str, emoji: str) -> str:
    """Build a small, safe, self-contained SVG sticker for fallback mascots.

    Guarantees the frontend always renders a proper mascot bubble (not a bare
    emoji) even when Gemini fails or returns unusable output.
    """
    color = accent_color if _is_valid_hex(accent_color) else "#0058a3"
    safe_emoji = (emoji or "✨").replace("<", "").replace(">", "").replace("&", "&amp;")
    return (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 200 200'>"
        f"<defs><radialGradient id='mg' cx='50%' cy='40%' r='60%'>"
        f"<stop offset='0%' stop-color='#ffffff'/>"
        f"<stop offset='100%' stop-color='{color}'/>"
        "</radialGradient></defs>"
        "<circle cx='100' cy='100' r='92' fill='url(#mg)' stroke='"
        f"{color}' stroke-width='4'/>"
        f"<text x='100' y='128' font-size='96' text-anchor='middle' "
        f"font-family='Segoe UI Emoji, Apple Color Emoji, sans-serif'>{safe_emoji}</text>"
        "</svg>"
    )


def _call_vertex_gemini_mascot(query: str) -> dict[str, Any]:
    project = os.getenv("VERTEX_PROJECT_ID") or os.getenv("GOOGLE_CLOUD_PROJECT")
    location = os.getenv("VERTEX_LOCATION") or os.getenv("GOOGLE_CLOUD_LOCATION") or "us-central1"
    model_name = os.getenv("VERTEX_INTENT_MODEL", "gemini-1.5-flash")

    if not project:
        raise RuntimeError("Missing VERTEX_PROJECT_ID or GOOGLE_CLOUD_PROJECT")

    import vertexai
    from vertexai.generative_models import GenerativeModel

    vertexai.init(project=project, location=location)
    model = GenerativeModel(model_name)

    prompt = f"""You are a creative SVG sticker artist. Generate a fun mascot sticker for this search: "{query}"

Return ONLY a valid JSON object with these exact fields:
{{
  "character_name": "catchy character name max 24 chars",
  "emoji": "single most fitting emoji",
  "tagline": "memorable fun phrase max 70 chars",
  "accent_color": "#hexcolor",
  "svg_code": "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 200 200'>...elements...</svg>"
}}

CRITICAL JSON rules (violating these breaks the response):
- The svg_code value MUST be a single JSON string on ONE line, no raw newlines, no tabs.
- Inside svg_code use ONLY single quotes for all SVG attributes (double quotes would break JSON).
- Do NOT wrap the JSON in markdown fences.

SVG rules:
- viewBox MUST be '0 0 200 200'.
- Max 25 SVG elements, simple cute cartoon style inspired by the query.
- Bright vibrant colors, circular or rounded background shape.
- Add a simple face if drawing a character (circle eyes, curved smile path).
- No <text>, no <script>, no <foreignObject>, no external references.
- Complete valid standalone SVG only.

Return ONLY the JSON, no markdown, no explanation."""

    # Mascot generation has a dedicated (shorter) timeout because the client
    # shows a local instant fallback within a couple of seconds — a long wait
    # here just delays the AI upgrade with no user benefit.
    timeout_sec = max(3, int(os.getenv("MASCOT_VERTEX_TIMEOUT_SECONDS", os.getenv("VERTEX_AI_TIMEOUT_SECONDS", "8"))))
    try:
        response = model.generate_content(prompt, request_options={"timeout": timeout_sec})
    except TypeError:
        # Older Vertex SDKs may not accept request_options.
        response = model.generate_content(prompt)
    response_text = getattr(response, "text", "") or ""
    if not response_text:
        raise RuntimeError("Empty mascot model response")

    # Primary path: parse as JSON (with tolerant repair for control chars).
    try:
        return _extract_json_object(response_text)
    except Exception as parse_exc:  # noqa: BLE001
        # Salvage path: JSON is malformed (very common when Gemini emits raw
        # SVG containing unescaped quotes). Try to recover each field via
        # regex so a good SVG isn't thrown away over a stray character.
        salvaged = _salvage_mascot_fields(response_text)
        if salvaged.get("svg_code") or salvaged.get("character_name"):
            logger.info("mascot salvage recovered fields after JSON parse error: %s", parse_exc)
            return salvaged
        raise


def _salvage_mascot_fields(raw_text: str) -> dict[str, Any]:
    """Best-effort recovery when Gemini returns malformed JSON.

    Extracts individual fields (character_name, emoji, tagline, accent_color)
    and the SVG payload directly from the raw model text so we still return an
    AI-generated mascot instead of falling back to the plain emoji bubble.
    """
    out: dict[str, Any] = {}

    def _capture(field: str) -> str | None:
        # Match `"field": "..."` allowing escaped quotes inside.
        m = re.search(
            rf'"{field}"\s*:\s*"((?:[^"\\]|\\.)*)"',
            raw_text,
            flags=re.DOTALL,
        )
        return m.group(1) if m else None

    for field in ("character_name", "emoji", "tagline", "accent_color"):
        val = _capture(field)
        if val is not None:
            out[field] = val

    # Extract a full <svg>...</svg> block directly from the raw response.
    svg_match = re.search(r"<svg[\s\S]*?</svg>", raw_text, flags=re.IGNORECASE)
    if svg_match:
        out["svg_code"] = svg_match.group(0)

    return out


def _validate_svg(svg: str) -> str:
    """Return svg if it looks like a safe self-contained SVG, else empty string."""
    if not svg:
        return ""
    s = svg.strip()
    if not s.lower().startswith("<svg") or "</svg>" not in s.lower():
        return ""
    # Reject anything that would execute or fetch external content.
    lowered = s.lower()
    for banned in ("<script", "javascript:", "<foreignobject", "onload=", "onclick=", "onerror="):
        if banned in lowered:
            return ""
    # Reasonable size cap (avoid pathological output).
    if len(s) > 20000:
        return ""
    return s


def generate_mascot_sticker(query: str) -> tuple[str, str, str, str, str, str, bool]:
    """
    Generate a mascot sticker (SVG + personality) for a search query via Vertex Gemini.

    Retries the Gemini call once on failure so a transient error doesn't
    downgrade the user to the plain emoji fallback. If Gemini succeeds but
    returns an unsafe/empty SVG, we still keep the AI-provided personality
    fields and only substitute a safe default SVG.

    Returns:
        tuple(character_name, emoji, tagline, accent_color, svg_code, source, fallback_used)
    """
    last_exc: Exception | None = None
    for attempt in range(2):
        try:
            raw = _call_vertex_gemini_mascot(query)
            character_name = str(raw.get("character_name") or query).strip()[:60] or query.title()
            emoji         = (str(raw.get("emoji") or "✨").strip() or "✨")[:8]
            tagline       = str(raw.get("tagline") or "").strip()[:120]
            accent_color  = str(raw.get("accent_color") or "#0058a3").strip()
            svg_code      = _validate_svg(str(raw.get("svg_code") or ""))

            if not _is_valid_hex(accent_color):
                accent_color = "#0058a3"

            # If the model gave good personality data but no usable SVG, keep
            # the mascot personality and provide a safe generated SVG so the
            # sticker still renders consistently.
            if not svg_code:
                svg_code = _build_fallback_svg(accent_color, emoji)

            logger.info(
                "mascot_generation source=gemini attempt=%d query=%s character=%s",
                attempt + 1, query[:80], character_name,
            )
            return character_name, emoji, tagline, accent_color, svg_code, "gemini", False

        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            logger.warning(
                "Mascot generation attempt %d failed: %s", attempt + 1, exc,
            )

    logger.warning("Mascot generation fallback after retries: %s", last_exc)
    q_lower = query.lower()
    for kw, (emoji, name, tagline, color) in _MASCOT_FALLBACKS.items():
        if kw in q_lower:
            return name, emoji, tagline, color, _build_fallback_svg(color, emoji), "fallback", True
    return (
        query.title(),
        "✨",
        f"Searching for {query}...",
        "#0058a3",
        _build_fallback_svg("#0058a3", "✨"),
        "fallback",
        True,
    )
