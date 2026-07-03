# Recommendations MVP - Phase 2 (Event-Driven Analytics)

## Overview
This document explains the current recommendation implementation delivered in Phase 2 for product-service.

Goals achieved:
1. Capture click/search behavior for user or anonymous session.
2. Build cooccurrence signals from click sequences.
3. Serve product-level and personalized recommendations.
4. Blend cooccurrence and semantic candidates (hybrid retrieval scaffold).
4. Expose data to frontend Home page "Products recommended for you" section.

Out of scope (intentionally deferred):
1. Cart signals.
2. UserDeleted anonymization/purge workflow.
3. Embedding/vector-based semantic recommendations (current semantic layer is token overlap scaffold).
4. ML learning-to-rank.

## Architecture Summary
Data flow:
1. Frontend calls analytics click/search endpoints.
2. product-service writes projection tables:
   1. user_recent_searches
   2. user_recent_clicks
   3. product_cooccurrence
3. Recommendation endpoints build candidates from:
  1. cooccurrence behavior graph
  2. lightweight semantic similarity (token overlap scaffold)
4. Candidate scores are merged with weighted ranking.
4. Optional event publishing emits analytics events (log/pubsub/kafka mode).

Key files:
1. [backend/product-service/app/routes/analytics_routes.py](backend/product-service/app/routes/analytics_routes.py)
2. [backend/product-service/app/events.py](backend/product-service/app/events.py)
3. [backend/product-service/app/models.py](backend/product-service/app/models.py)
4. [backend/product-service/app/schemas.py](backend/product-service/app/schemas.py)
5. [backend/product-service/alembic/versions/20260703_0003_phase2_event_driven_analytics.py](backend/product-service/alembic/versions/20260703_0003_phase2_event_driven_analytics.py)
6. [frontend/src/services/api.js](frontend/src/services/api.js)
7. [frontend/src/pages/Home.jsx](frontend/src/pages/Home.jsx)

## Database Objects
New tables in product_db:
1. user_recent_searches
2. user_recent_clicks
3. product_cooccurrence

Important notes:
1. These tables belong to product-service and must be created in product_db.
2. Recommendation quality depends on click volume and product coverage.

## API Contract (Current)

### 1) Log click event
Endpoint:
POST /api/v1/analytics/click-log

Request example:
```json
{
  "product_id": 5516,
  "session_id": "sess_gke_01",
  "query_text": "storage"
}
```

Response example:
```json
{
  "status": "logged",
  "product_id": 5516,
  "cooccurrence_pairs_updated": 1
}
```

### 2) Get recent clicks
Endpoint:
GET /api/v1/analytics/user-recent-clicks?session_id=sess_gke_01

### 3) Product-level recommendations
Endpoint:
GET /api/v1/analytics/recommendations/{product_id}?limit=5

Response example:
```json
{
  "recommendations": [
    {
      "product_id": 5520,
      "title": "Stool",
      "price": 799.0,
      "currency": "JPY",
      "brand": "IKEA",
      "score": 1.0,
      "reason": "because_you_clicked",
      "signals": {
        "behavior": 1.0,
        "semantic": 0.0,
        "combined": 1.0
      }
    }
  ],
  "total_count": 1,
  "source": "hybrid-cooccurrence-semantic"
}
```

### 4) Personalized recommendations
Endpoint:
GET /api/v1/analytics/personalized-recommendations?session_id=sess_gke_01&limit=5

Possible source values:
1. personalized-cooccurrence
2. personalized-cooccurrence-fallback
3. hybrid-personalized-cooccurrence-semantic

Why fallback exists:
1. Sparse session histories can produce only already-clicked neighbors.
2. Fallback returns strongest related graph items instead of empty output.

## Hybrid Ranking Weights
Environment variables (optional):
1. RECOMMENDER_BEHAVIOR_WEIGHT (default 0.7)
2. RECOMMENDER_SEMANTIC_WEIGHT (default 0.3)

Current semantic mode:
1. Lightweight token-overlap similarity from product title and brand.
2. Category bonus is applied when category matches seed products.
3. This is a scaffold until embedding/vector retrieval is enabled.

### 5) Log search event
Endpoint:
POST /api/v1/analytics/search-log

Purpose:
1. Updates user/search projections.
2. Backfills recommendation context when click and query are linked.

## Event Publishing Modes
Controlled by EVENT_PUBLISHER env var in product-service:
1. log (default)
2. pubsub
3. kafka

Additional env vars:
1. GOOGLE_CLOUD_PROJECT (required for pubsub)
2. ANALYTICS_EVENTS_TOPIC (optional, default analytics-events)
3. KAFKA_BOOTSTRAP_SERVERS (required for kafka)
4. KAFKA_ANALYTICS_TOPIC (optional, default analytics-events)

## Frontend Integration Behavior
Home page recommendation section now:
1. Calls personalized recommendation API on page load.
2. Logs click events when product card is opened.
3. Falls back to non-featured product list if personalized list is empty.

This behavior is implemented in:
1. [frontend/src/pages/Home.jsx](frontend/src/pages/Home.jsx)
2. [frontend/src/services/api.js](frontend/src/services/api.js)

## Deployment Checklist
1. Build and push updated product-service image to JFrog.
2. Build and push updated frontend image to JFrog.
3. Update deployment image tags in GKE.
4. Verify rollout status for product and frontend deployments.
5. Run smoke tests below.

## Smoke Test (GKE via Port Forward)
Start port-forward:
```bash
kubectl -n default port-forward svc/product-service 8080:80
```

Run tests:
```bash
curl -X POST "http://127.0.0.1:8080/api/v1/analytics/click-log" -H "Content-Type: application/json" -d '{"product_id":5516,"session_id":"sess_gke_01","query_text":"storage"}'
curl -X POST "http://127.0.0.1:8080/api/v1/analytics/click-log" -H "Content-Type: application/json" -d '{"product_id":5520,"session_id":"sess_gke_01","query_text":"chair"}'
curl "http://127.0.0.1:8080/api/v1/analytics/user-recent-clicks?session_id=sess_gke_01"
curl "http://127.0.0.1:8080/api/v1/analytics/recommendations/5516?limit=5"
curl "http://127.0.0.1:8080/api/v1/analytics/personalized-recommendations?session_id=sess_gke_01&limit=5"
```

Expected minimum:
1. click-log returns status logged.
2. second click-log returns cooccurrence_pairs_updated >= 1.
3. recommendations/{product_id} returns total_count >= 1.
4. personalized may return fallback source for sparse data.

## Next Development (Monday onward)
Recommended sequence:
1. Keep cart/checkout merge independent from recommendation changes.
2. Rebase recommendation branch after cart/checkout integration.
3. Add hybrid candidate retrieval:
   1. cooccurrence candidates
   2. semantic candidates via embeddings
   3. weighted rerank
4. Add recommendation explanation tags in API response.
5. Add metrics dashboard for recommendation CTR.

## Known Limitations
1. Current ranking is graph-based and rule-weighted (not ML ranker).
2. Cold-start users rely on fallback behavior.
3. High-quality personalization requires more interaction data volume.