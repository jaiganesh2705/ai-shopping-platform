"""
Intent → DB Category Resolver
=============================

Bridges the *semantic* labels Gemini returns for a search query
(e.g. ``categories=["furniture", "home decor"]``) with the **real**
category taxonomy stored in the database (e.g. ``Furniture > Sit & Relax``,
``Home Decor > Bright Living``).

Why this exists
---------------
The AI intent extractor invents free-form category tags. Products, however,
are filed under a strict merchandising taxonomy (see
``scripts/seed_categories.py``). Without this bridge, an "AI-assisted
search" banner might advertise ``categories=[furniture, home decor]`` while
individual product cards show unrelated internal categories like
``Light Control`` — because keyword recall alone leaks products across
taxonomy branches.

This module:

1. Provides a **static alias map** (``INTENT_CATEGORY_MAP``) from AI labels,
   intent names, and strong single-word keywords → DB category ``slug``s.
2. Exposes ``resolve_intent_to_categories(db, intent_payload)`` which
   returns both the concrete ``category_id`` list (for SQL filtering) and
   a human-readable display list (for the UI banner and facet chips).

Design notes
------------
* Parent slugs are automatically expanded to their **child** categories,
  because products in the catalogue are filed against leaf categories, not
  the top-level parent.
* Empty result → caller must degrade gracefully (keep current
  keyword-only recall). We never raise.
* No I/O beyond a single ``SELECT`` on ``categories`` (cached by SQLAlchemy
  session).
"""

from __future__ import annotations

from typing import Iterable

from sqlalchemy.orm import Session

from app.models import Category


# ---------------------------------------------------------------------------
# Static semantic-label → DB slug mapping
# ---------------------------------------------------------------------------
#
# Keys are lowercase, whitespace-normalized. They can be:
#   * AI category strings ("furniture", "home decor")
#   * AI intent names ("living_room_decor", "bedroom_setup")
#   * Strong single-word keywords ("curtains", "sofa")
#
# Values are DB category slugs from ``scripts/seed_categories.py``. Parent
# slugs get expanded to their children by ``resolve_intent_to_categories``.

INTENT_CATEGORY_MAP: dict[str, list[str]] = {
    # ── Furniture family ────────────────────────────────────────────────
    "furniture":                 ["furniture"],
    "chair":                     ["chairs"],
    "chairs":                    ["chairs"],
    "seating":                   ["chairs", "sofas-armchairs"],
    "sofa":                      ["sofas-armchairs"],
    "sofas":                     ["sofas-armchairs"],
    "couch":                     ["sofas-armchairs"],
    "couches":                   ["sofas-armchairs"],
    "armchair":                  ["sofas-armchairs"],
    "recliner":                  ["sofas-armchairs"],
    "bed":                       ["beds-mattresses"],
    "beds":                      ["beds-mattresses"],
    "mattress":                  ["beds-mattresses"],
    "mattresses":                ["beds-mattresses"],
    "table":                     ["tables-desks"],
    "tables":                    ["tables-desks"],
    "desk":                      ["tables-desks"],
    "desks":                     ["tables-desks"],
    "workspace":                 ["tables-desks", "chairs"],
    "workstation":               ["tables-desks", "chairs"],
    "office":                    ["tables-desks", "chairs"],
    "home office":               ["tables-desks", "chairs"],
    "study":                     ["tables-desks", "chairs"],
    "bathroom furniture":        ["bathroom-furniture-storage"],
    "bathroom":                  ["bathroom-furniture-storage", "bathroom-textiles"],

    # ── Sleep & Comfort (bedding, textiles, curtains) ──────────────────
    "sleep":                     ["bedding-soft-furnishings", "beds-mattresses"],
    "sleep and comfort":         ["bedding-soft-furnishings"],
    "bedding":                   ["bedding-soft-furnishings"],
    "linens":                    ["textiles"],
    "textiles":                  ["textiles"],
    "duvet":                     ["textiles"],
    "quilt":                     ["textiles"],
    "pillow":                    ["textiles"],
    "pillows":                   ["textiles"],
    "cushion":                   ["textiles", "decoration"],
    "cushions":                  ["textiles", "decoration"],
    "throw":                     ["textiles"],
    "throws":                    ["textiles"],
    "blanket":                   ["textiles"],
    "blankets":                  ["textiles"],
    "curtain":                   ["curtains-blinds"],
    "curtains":                  ["curtains-blinds"],
    "blind":                     ["curtains-blinds"],
    "blinds":                    ["curtains-blinds"],
    "drape":                     ["curtains-blinds"],
    "drapes":                    ["curtains-blinds"],
    "window treatments":         ["curtains-blinds"],
    "bedroom":                   ["beds-mattresses", "textiles", "curtains-blinds", "decoration"],

    # ── Kitchen & Dining ────────────────────────────────────────────────
    "kitchen":                   ["kitchen-dining"],
    "kitchen and dining":        ["kitchen-dining"],
    "cooking":                   ["kitchenware-tableware"],
    "cookware":                  ["kitchenware-tableware"],
    "dining":                    ["kitchenware-tableware", "tables-desks"],
    "tableware":                 ["kitchenware-tableware"],
    "utensils":                  ["kitchenware-tableware"],
    "kitchenware":               ["kitchenware-tableware"],

    # ── Storage & Organization ─────────────────────────────────────────
    "storage":                   ["storage-organization"],
    "organization":              ["storage-organization"],
    "organisation":              ["storage-organization"],
    "organizer":                 ["small-storage-organisers"],
    "organizers":                ["small-storage-organisers"],
    "shelf":                     ["storage-organisation"],
    "shelves":                   ["storage-organisation"],
    "shelving":                  ["storage-organisation"],
    "wardrobe":                  ["storage-organisation"],
    "wardrobes":                 ["storage-organisation"],
    "cabinet":                   ["storage-organisation"],
    "cabinets":                  ["storage-organisation"],
    "closet":                    ["storage-organisation"],

    # ── Home Decor (visual interior goods) ─────────────────────────────
    "decor":                     ["home-decor-interior-goods"],
    "home decor":                ["home-decor-interior-goods"],
    "home_decor":                ["home-decor-interior-goods"],
    "home decoration":           ["home-decor-interior-goods"],
    "interior":                  ["home-decor-interior-goods"],
    "interior decor":            ["home-decor-interior-goods"],
    "decoration":                ["decoration"],
    "decorations":               ["decoration"],
    "vase":                      ["decoration"],
    "vases":                     ["decoration"],
    "wall art":                  ["decoration"],
    "wall_art":                  ["decoration"],
    "artwork":                   ["decoration"],
    "candle":                    ["decoration"],
    "candles":                   ["decoration"],
    "lighting":                  ["lighting"],
    "lamp":                      ["lighting"],
    "lamps":                     ["lighting"],
    "chandelier":                ["lighting"],
    "pendant":                   ["lighting"],
    "rug":                       ["rugs-doormats"],
    "rugs":                      ["rugs-doormats"],
    "carpet":                    ["rugs-doormats"],
    "carpets":                   ["rugs-doormats"],
    "doormat":                   ["rugs-doormats"],
    "doormats":                  ["rugs-doormats"],
    "mat":                       ["rugs-doormats"],

    # ── Composite "room" intents ───────────────────────────────────────
    # Living room décor spans multiple parent branches; enumerate the
    # leaves so the SQL filter is precise.
    "living room":               ["sofas-armchairs", "tables-desks", "decoration",
                                  "lighting", "rugs-doormats", "curtains-blinds"],
    "living_room":               ["sofas-armchairs", "tables-desks", "decoration",
                                  "lighting", "rugs-doormats", "curtains-blinds"],
    "living_room_decor":         ["sofas-armchairs", "tables-desks", "decoration",
                                  "lighting", "rugs-doormats", "curtains-blinds",
                                  "textiles"],
    "living":                    ["sofas-armchairs", "tables-desks", "decoration",
                                  "lighting", "rugs-doormats"],
    "lounge":                    ["sofas-armchairs", "decoration", "lighting"],

    # ── Daily essentials ────────────────────────────────────────────────
    "cleaning":                  ["cleaning-laundry"],
    "laundry":                   ["cleaning-laundry"],
    "bathroom textiles":         ["bathroom-textiles"],
    "towel":                     ["bathroom-textiles"],
    "towels":                    ["bathroom-textiles"],

    # ── Lifestyle ───────────────────────────────────────────────────────
    "outdoor":                   ["outdoor-garden"],
    "outdoor furniture":         ["outdoor-garden"],
    "garden":                    ["outdoor-garden"],
    "gardening":                 ["outdoor-garden"],
    "patio":                     ["outdoor-garden"],
    "balcony":                   ["outdoor-garden"],
    "kids":                      ["kids-baby"],
    "baby":                      ["kids-baby"],
    "children":                  ["kids-baby"],
    "child":                     ["kids-baby"],
    "nursery":                   ["kids-baby"],
    "pet":                       ["pet-supplies"],
    "pets":                      ["pet-supplies"],
    "dog":                       ["pet-supplies"],
    "cat":                       ["pet-supplies"],
    "festive":                   ["festive"],
    "festival":                  ["festive"],
    "diwali":                    ["festive"],
    "christmas":                 ["festive"],
    "holiday":                   ["festive"],
    "seasonal":                  ["festive"],
}


# Suffixes stripped from Gemini's intent names before lookup
# (e.g. "living_room_decor_search" → "living_room_decor").
_INTENT_SUFFIXES = ("_search", "_query", "_shopping", "_lookup")


def _candidate_tokens(intent_payload: dict) -> set[str]:
    """Collect every lowercase token to probe against ``INTENT_CATEGORY_MAP``."""
    tokens: set[str] = set()

    # 1. AI-returned category tags (highest signal)
    for c in intent_payload.get("categories") or []:
        if isinstance(c, str):
            t = c.strip().lower()
            if t:
                tokens.add(t)
                tokens.add(t.replace("_", " "))
                tokens.add(t.replace(" ", "_"))

    # 2. The intent name itself, minus common suffixes
    intent_name = str(intent_payload.get("intent") or "").strip().lower()
    if intent_name and intent_name != "general_search":
        tokens.add(intent_name)
        for suffix in _INTENT_SUFFIXES:
            if intent_name.endswith(suffix):
                tokens.add(intent_name[: -len(suffix)])
        tokens.add(intent_name.replace("_", " "))

    # 3. Strong single-word keywords already present in the map
    #    (skips style tokens like "cozy" that aren't category signals)
    for kw in (intent_payload.get("keywords") or [])[:16]:
        if isinstance(kw, str):
            k = kw.strip().lower()
            if k and k in INTENT_CATEGORY_MAP:
                tokens.add(k)

    return {t for t in tokens if t}


def _lookup_slugs(tokens: Iterable[str]) -> set[str]:
    """Turn candidate tokens into the union of mapped DB slugs."""
    matched: set[str] = set()
    for token in tokens:
        slugs = INTENT_CATEGORY_MAP.get(token)
        if slugs:
            matched.update(slugs)
    return matched


def resolve_intent_to_categories(
    db: Session,
    intent_payload: dict,
) -> tuple[list[int], list[str]]:
    """
    Map an AI intent payload to concrete DB category IDs + display names.

    Args:
        db: SQLAlchemy session (used to expand parent slugs into their
            children and to resolve slugs → ``category_id``).
        intent_payload: Payload from ``extract_search_intent`` — dict with
            ``intent``, ``categories``, ``keywords`` keys.

    Returns:
        ``(category_ids, display_names)``. Both empty when no confident
        mapping is found — callers should treat this as "no taxonomy
        constraint" and fall back to keyword recall.

        * ``category_ids`` are the leaf category IDs to use in
          ``Product.category_id.in_(...)`` filters.
        * ``display_names`` is a small (parent-preferring) list of
          human-readable names for the UI banner and chips.
    """
    if not isinstance(intent_payload, dict) or not intent_payload:
        return [], []

    tokens = _candidate_tokens(intent_payload)
    if not tokens:
        return [], []

    matched_slugs = _lookup_slugs(tokens)
    if not matched_slugs:
        return [], []

    # One query to build slug → row and parent_id → children maps.
    all_rows = (
        db.query(Category.id, Category.name, Category.slug, Category.parent_id)
        .filter(Category.is_active.is_(True))
        .all()
    )
    by_slug = {row.slug: row for row in all_rows}
    children_of: dict[int, list] = {}
    for row in all_rows:
        if row.parent_id is not None:
            children_of.setdefault(row.parent_id, []).append(row)

    leaf_ids: dict[int, str] = {}
    parent_display: list[str] = []
    leaf_display: list[str] = []

    for slug in matched_slugs:
        row = by_slug.get(slug)
        if not row:
            continue
        kids = children_of.get(row.id) or []
        if kids:
            # Parent slug → expand to leaves (products are filed on leaves).
            for kid in kids:
                leaf_ids[kid.id] = kid.name
            if row.name not in parent_display:
                parent_display.append(row.name)
        else:
            # Already a leaf.
            leaf_ids[row.id] = row.name
            if row.name not in leaf_display:
                leaf_display.append(row.name)

    if not leaf_ids:
        return [], []

    # Prefer parent names in the banner for compactness; fall back to leaf
    # names when only leaves matched. Cap at 6 for UI hygiene.
    display_names = (parent_display or leaf_display)[:6]

    return list(leaf_ids.keys()), display_names
