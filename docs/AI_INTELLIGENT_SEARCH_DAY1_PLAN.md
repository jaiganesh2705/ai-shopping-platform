# Intelligent Search MVP Plan (Wednesday to Friday)

## Goal
Deliver an optimized and intelligent search MVP that understands natural language queries (example: move-out scenario), returns relevant products, and is ready for stakeholder demo by Friday.

## Business Requirement
When users type conversational intent in the search bar, the system should understand intent and return relevant product sets, not only keyword matches.

Example query:
- "I am going to move out from one place to another place"

Expected behavior:
- Identify intent such as `move_out`
- Return relevant product categories and products (packing, storage, essentials)

## Scope
### In Scope (This Week)
1. Natural language intent parsing using Gemini 1.5 Flash via Vertex AI
2. Strict normalized contract for intent output
3. Fallback parser for resilience when AI fails
4. Hybrid retrieval and ranking using existing search + intent boosts
5. Basic frontend integration for AI search response
6. Minimal analytics logs for query, intent, source, latency

### Out of Scope (Next Iteration)
1. Cart-driven personalization engine
2. Embeddings/vector search pipeline
3. A/B testing framework
4. Advanced recommendation learning loops

## Security and Authentication
1. Do not use model API keys
2. Use IAM-based access only
3. Local development through ADC
4. Deployed runtime through service-to-service credentials

## Branch and Release Strategy
1. Keep current OTP branch isolated
2. Create a dedicated branch from latest `develop`
3. Recommended branch: `feature/ai-intelligent-search-mvp`
4. Commit in small logical units and raise PR to `develop`
5. No direct push to `develop`

## Architecture (MVP)
1. User sends natural language query
2. Intent service calls Gemini on Vertex and extracts structured intent
3. If AI fails, fallback parser generates structured intent
4. Existing search engine fetches candidates
5. Ranker boosts products based on intent categories/keywords
6. API returns normalized payload + ranked products + metadata

## API Contract
### Request
```json
{
  "query": "i am moving to new house",
  "limit": 20,
  "offset": 0
}
```

### Intent Payload (Required)
```json
{
  "intent": "move_out",
  "categories": ["storage", "packing", "home_essentials"],
  "keywords": ["boxes", "organizer", "moving tape"],
  "price_hint": "mid"
}
```

### Response Metadata
```json
{
  "source": "gemini",
  "latency_ms": 425,
  "fallback_used": false
}
```

## Day-by-Day Execution Plan
## Day 1 (Wednesday): Foundation + Intent Engine
1. Create feature branch from latest develop
2. Implement Vertex Gemini parser service
3. Enforce strict intent JSON contract
4. Add fallback parser for timeout/error/schema-failure
5. Add structured logs for query, intent, source, latency

Deliverable:
1. Endpoint accepts natural language and returns normalized intent payload

## Day 2 (Thursday): Hybrid Search + API Integration
1. Create intent-to-category/keyword mapping for top scenarios
2. Integrate intent output with existing search retrieval
3. Implement ranking boosts using:
- category relevance
- keyword relevance
- stock
- rating
- featured/popularity
4. Finalize combined response format for frontend

Deliverable:
1. End-to-end backend AI search endpoint returning ranked products

## Day 3 (Friday): UI Wiring + Hardening + Demo
1. Wire frontend search flow to AI endpoint
2. Add graceful fallback UX message when AI path fails
3. Run smoke tests on primary scenarios
4. Fix blockers and finalize demo script
5. Prepare PR notes and screenshots

Deliverable:
1. Demo-ready intelligent search experience for business review

## Acceptance Criteria
1. Natural language query maps to deterministic intent structure
2. Response always includes `intent`, `categories`, `keywords`, `price_hint`
3. AI failure does not break endpoint due to fallback parser
4. Move-out scenario returns context-relevant products
5. Logs include query summary, intent, source, latency

## Test Scenarios
1. Move-out scenario
- Query: "I am going to move out from one place to another place"
- Expected intent: `move_out`

2. Work-from-home scenario
- Query: "Need setup for work from home"
- Expected intent: `wfh_setup`

3. Guest-arrival scenario
- Query: "Guests coming home this weekend"
- Expected intent: `guest_preparation`

4. Fallback validation
- Disable Vertex access and verify response remains valid with `source: fallback`

## Risk Register and Mitigation
1. Vertex access blocked or role issue
- Mitigation: verify ADC and IAM on Day 1 morning; keep fallback parser ready

2. Unstable model output shape
- Mitigation: strict schema validator and defensive parser

3. Response latency high
- Mitigation: timeout control + fallback + limit prompt size

4. Product relevance complaints
- Mitigation: maintain intent mapping table and tuning knobs for boosts

## Daily Effort Plan
1. Minimum: 5 focused hours/day
2. Recommended: 6 to 7 hours/day
3. Suggested split:
- 2 hours implementation
- 2 hours integration/testing
- 1 to 3 hours bug fixing, logs review, and updates

## Status Reporting Template (Daily)
1. Completed today
2. In progress
3. Blockers
4. Plan for next day
5. Demo readiness percentage

## File-Level Implementation Targets
1. `backend/product-service/app/schemas.py`
- Add request/response schema for AI intent search

2. `backend/product-service/app/search.py`
- Add helper utilities for fallback intent normalization and ranking boosts

3. `backend/product-service/app/routes/search_routes.py` or new AI route module
- Add AI intent search endpoint

4. `backend/product-service/requirements.txt`
- Add Vertex AI client dependencies if missing

5. `frontend/src/pages/SearchResults.jsx`
- Integrate new response format and display grouped sections

## Definition of Done (Friday)
1. AI search endpoint integrated and callable from UI
2. Move-out query demo works consistently
3. Fallback path tested and documented
4. Logs available for troubleshooting and demo metrics
5. PR ready against `develop` with summary and test evidence
