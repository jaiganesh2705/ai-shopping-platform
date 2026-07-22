"""Shared AI reranking and storytelling utilities for dynamic collections."""

import json
import logging
import os
import re
from typing import Any

logger = logging.getLogger("product-service.ai-rerank")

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
    "home",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "the",
    "to",
    "with",
}


def _tokenize(text: str) -> set[str]:
    tokens = [t for t in re.split(r"[^a-z0-9]+", (text or "").lower()) if len(t) >= 3]
    return {t for t in tokens if t not in _STOPWORDS}


def _jaccard(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    union = left | right
    if not union:
        return 0.0
    return len(left & right) / len(union)


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = sum(a * a for a in vec_a) ** 0.5
    norm_b = sum(b * b for b in vec_b) ** 0.5
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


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


def _get_vertex_embeddings(texts: list[str]) -> list[list[float]]:
    project = os.getenv("VERTEX_PROJECT_ID") or os.getenv("GOOGLE_CLOUD_PROJECT")
    location = os.getenv("VERTEX_LOCATION") or os.getenv("GOOGLE_CLOUD_LOCATION") or "us-central1"
    model_name = os.getenv("VERTEX_EMBEDDING_MODEL", "text-embedding-005")
    if not project:
        raise RuntimeError("Missing VERTEX_PROJECT_ID or GOOGLE_CLOUD_PROJECT")

    import vertexai
    from vertexai.language_models import TextEmbeddingModel

    vertexai.init(project=project, location=location)
    model = TextEmbeddingModel.from_pretrained(model_name)

    vectors: list[list[float]] = []
    batch_size = 20
    for index in range(0, len(texts), batch_size):
        batch = texts[index : index + batch_size]
        embeddings = model.get_embeddings(batch)
        vectors.extend([entry.values for entry in embeddings])
    return vectors


def compute_prompt_product_embedding_similarities(prompt: str, products: list[Any]) -> dict[int, float]:
    """Return per-product similarity using Vertex embeddings with lexical fallback."""
    if not products:
        return {}

    product_texts: list[str] = []
    product_ids: list[int] = []
    for product in products:
        product_ids.append(product.id)
        product_texts.append(
            " ".join(
                [
                    product.title or "",
                    product.short_description or "",
                    product.description or "",
                    product.brand or "",
                    product.category.name if getattr(product, "category", None) and product.category.name else "",
                ]
            )
        )

    try:
        vectors = _get_vertex_embeddings([prompt] + product_texts)
        if len(vectors) != len(product_texts) + 1:
            raise RuntimeError("Embedding vector count mismatch")

        query_vector = vectors[0]
        scores: dict[int, float] = {}
        for pid, vector in zip(product_ids, vectors[1:]):
            scores[pid] = max(0.0, _cosine_similarity(query_vector, vector))
        return scores
    except Exception as exc:  # noqa: BLE001
        logger.warning("Embedding similarity fallback activated: %s", exc)
        query_tokens = _tokenize(prompt)
        fallback_scores: dict[int, float] = {}
        for pid, text in zip(product_ids, product_texts):
            fallback_scores[pid] = _jaccard(query_tokens, _tokenize(text))
        return fallback_scores


def _call_vertex_storytelling(prompt: str, intent: str, hero_title: str, products: list[dict[str, Any]]) -> dict[str, Any]:
    project = os.getenv("VERTEX_PROJECT_ID") or os.getenv("GOOGLE_CLOUD_PROJECT")
    location = os.getenv("VERTEX_LOCATION") or os.getenv("GOOGLE_CLOUD_LOCATION") or "us-central1"
    model_name = os.getenv("VERTEX_INTENT_MODEL", "gemini-1.5-flash")
    if not project:
        raise RuntimeError("Missing VERTEX_PROJECT_ID or GOOGLE_CLOUD_PROJECT")

    import vertexai
    from vertexai.generative_models import GenerativeModel

    vertexai.init(project=project, location=location)
    model = GenerativeModel(model_name)

    shortlist = [
        {
            "title": p.get("title"),
            "brand": p.get("brand"),
            "category": p.get("category"),
        }
        for p in products[:8]
    ]

    prompt_text = f"""
You are an ecommerce AI stylist. Create collection storytelling copy.

Return ONLY valid JSON with schema:
{{
  "section_title": "max 80 chars",
  "section_subtitle": "max 180 chars",
  "story_intro": "2-3 sentences, max 320 chars",
  "badges": ["max 6 badges"],
  "product_snippets": [
    {{"title":"exact product title", "snippet":"max 120 chars"}}
  ]
}}

Context:
- user_prompt: {prompt}
- intent: {intent}
- hero_title: {hero_title}
- products: {json.dumps(shortlist)}

Keep tone premium, warm, and design-forward.
""".strip()

    response = model.generate_content(prompt_text)
    response_text = getattr(response, "text", "") or ""
    if not response_text:
        raise RuntimeError("Storytelling model response empty")

    return _extract_json_object(response_text)


def generate_collection_storytelling(
    prompt: str,
    intent: str,
    hero_title: str | None,
    products: list[dict[str, Any]],
) -> dict[str, Any]:
    fallback_title = hero_title or "AI Curated Collection"
    fallback = {
        "section_title": fallback_title,
        "section_subtitle": f"Designed for '{prompt[:120]}'",
        "story_intro": "A thoughtful AI-curated mix balancing style, utility, and price tone for your space.",
        "badges": ["AI Curated", "Intent Aware", "Style Story"],
        "product_snippets": [
            {
                "title": product.get("title"),
                "snippet": f"A strong match for your {intent.replace('_', ' ')} mood and layout goals.",
            }
            for product in products[:12]
            if product.get("title")
        ],
    }

    try:
        generated = _call_vertex_storytelling(
            prompt=prompt,
            intent=intent,
            hero_title=hero_title or "",
            products=products,
        )

        section_title = str(generated.get("section_title") or fallback["section_title"]).strip()[:80]
        section_subtitle = str(generated.get("section_subtitle") or fallback["section_subtitle"]).strip()[:180]
        story_intro = str(generated.get("story_intro") or fallback["story_intro"]).strip()[:320]
        badges = [str(b).strip()[:30] for b in (generated.get("badges") or []) if str(b).strip()][:6]
        if not badges:
            badges = fallback["badges"]

        snippet_map: dict[str, str] = {}
        for row in generated.get("product_snippets") or []:
            title = str(row.get("title") or "").strip()
            snippet = str(row.get("snippet") or "").strip()
            if title and snippet:
                snippet_map[title] = snippet[:120]

        product_snippets = []
        for product in products:
            title = product.get("title")
            if not title:
                continue
            product_snippets.append(
                {
                    "title": title,
                    "snippet": snippet_map.get(
                        title,
                        f"Selected for your {intent.replace('_', ' ')} taste and functional needs.",
                    ),
                }
            )

        return {
            "section_title": section_title,
            "section_subtitle": section_subtitle,
            "story_intro": story_intro,
            "badges": badges,
            "product_snippets": product_snippets,
        }
    except Exception as exc:  # noqa: BLE001
        logger.warning("Storytelling fallback activated: %s", exc)
        return fallback
