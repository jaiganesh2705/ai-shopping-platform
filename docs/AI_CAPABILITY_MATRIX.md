# AI Capability Matrix

This matrix provides a comprehensive overview of the AI-powered features implemented in the AI Shopping Platform POC.

| Feature | Model/Method | Endpoint(s) | Fallback Mechanism | Metrics & Tracking | Demo Path (Frontend) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1. Intent-Driven Search** | `gemini-1.5-flash` | `POST /product/search/intent` | Standard lexical keyword search. | `ai_usage_logs` (token count, cost, latency), Search conversion rate. | `/` (Main search bar) |
| **2. AI Storytelling Collections** | `gemini-1.5-flash` (story), `text-embedding-004` (products) | `POST /product/ai-collection` | Returns products based on keyword match without a story. | `ai_usage_logs`, User engagement (clicks, add-to-cart from collection). | `/aicollection` |
| **3. AI Reranking & Personalization** | Online Learning (custom weights), `text-embedding-004` (semantic score) | `POST /product/search` | Default lexical relevance score (BM25). | `ai_ranking_weights` (continuously updated), A/B testing on ranking performance. | `/` (Implicit in all search results) |
| **4. Hybrid Recommendations** | Collaborative Filtering (`product_cooccurrence`), Semantic Similarity (`text-embedding-004`) | `GET /product/recommendations/personalized/{user_id}` | Popular items, recently viewed items. | Recommendation CTR, Add-to-cart rate from recommendations. | `/` (Home page) |
| **5. Generative Ad Copy** | `gemini-1.5-flash` | `GET /ads/home-announcements` | Pre-defined, static ad templates. | `ai_usage_logs`, Ad CTR, User engagement with announced products. | `/` (Home page announcement banner) |
| **6. AI-Generated UI Themes** | `gemini-1.5-flash` | `POST /product/generate-theme` | Hash-based deterministic color palette from username. | `ai_usage_logs`, Feature adoption rate. | `/mypage` |
| **7. AI-Generated Mascot** | `gemini-1.5-flash` | `POST /product/generate-mascot` | Pre-defined set of SVG mascots selected based on keywords. | `ai_usage_logs`, User interaction with mascot. | `/` (Visible on search results page) |
| **8. AI-Powered Search Facets** | Heuristic keyword analysis on search results. | `POST /product/search` | No facets are displayed if no logical groups are found. | Facet usage rate, Search refinement rate. | `/` (Filter sidebar on search results) |
| **9. Automated Synonym Expansion** | Manual + Potential for embedding-based suggestions. | (Implicit in search) | Search uses only the original query term. | Manual review, search success rate for long-tail keywords. | `/` (Implicit in all search queries) |
| **10. AI Cost & Usage Tracking** | Simple token counting and cost estimation model. | `GET /ai-usage/summary` | N/A | `ai_usage_logs` table stores all data. | `/aicost` |
| **11. Online Learning for Reranking** | Custom feedback loop updating `ai_ranking_weights`. | `POST /analytics/log/interaction` | Weights remain static or are updated manually. | Model weight drift, A/B test results over time. | (Backend process) |
