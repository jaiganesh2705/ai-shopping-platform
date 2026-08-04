# AI in E-Commerce POC: Presentation Content

Here is the structured content for your presentation. You can copy and paste this into a PowerPoint or Google Slides deck.

---

### Slide 1: Title Slide

**AI-Powered E-Commerce Platform: A Technical Deep Dive**

*Proof of Concept Overview*
*Date: July 22, 2026*

---

### Slide 2: Agenda

1.  **Vision:** The "Why" Behind Our AI Integration
2.  **Core AI Capabilities:** A tour of the 11 AI features we built.
3.  **Technical Architecture:** How it all works together.
4.  **Resilience & Cost Management:** Our strategy for fallback and tracking.
5.  **Live Demo Paths**
6.  **Q&A**

---

### Slide 3: The Vision: Beyond Keywords

*   **Problem:** Traditional e-commerce search is rigid. Users think in concepts ("a gift for my tech-savvy friend"), but search bars demand keywords ("100W GaN charger").
*   **Solution:** We used Generative AI and Machine Learning to create a more intuitive, personalized, and engaging shopping experience that understands user *intent*.
*   **Core Technology:** Google's Vertex AI, specifically the `Gemini 1.5 Flash` and `text-embedding-004` models.

---

### Slide 4: AI Capability 1: Intent-Driven Search

*   **What it is:** Users can type natural language queries (e.g., "something for a beach party"). The AI extracts key attributes (Occasion: Party, Location: Beach) and translates them into a structured database query.
*   **How we achieved it:**
    *   The frontend sends the user's raw query to the `/product/search/intent` endpoint.
    *   A `gemini-1.5-flash` model, guided by a specific prompt, analyzes the query and returns a JSON object with structured search parameters.
    *   **Fallback:** If the AI fails or the query is simple, the system reverts to a standard keyword search.

---

### Slide 5: AI Capability 2 & 3: AI Storytelling & Reranking

*   **What it is:**
    1.  **AI Collections:** Generates a themed collection of products with a unique, narrative "story" (e.g., "A Perfect Day in the Park").
    2.  **AI Reranking:** Reorders search results based on a blend of lexical relevance, semantic similarity, and learned user preferences.
*   **How we achieved it:**
    *   **Collections (`/product/ai-collection`):** We find semantically similar products using vector embeddings (`text-embedding-004`) and then use `Gemini` to write a creative story for the collection.
    *   **Reranking (in `/product/search`):** A custom algorithm combines multiple scores. An online learning model continuously adjusts the weights of these scores based on user interactions.

---

### Slide 6: AI Capability 4: Hybrid Recommendation Engine

*   **What it is:** The home page displays personalized product recommendations for each user.
*   **How we achieved it (`/product/recommendations/personalized/{user_id}`):**
    *   We built a **hybrid model** that combines two signals:
        1.  **Collaborative Filtering:** "Users who bought X also bought Y" (from `product_cooccurrence` table).
        2.  **Semantic Similarity:** "Products that are conceptually similar" (using `text-embedding-004` vectors).
    *   This provides both popular and novel recommendations.
    *   **Fallback:** Shows globally popular or recently viewed items.

---

### Slide 7: AI Capability 5, 6, 7: Generative UI

*   **What it is:** Using AI to generate creative, dynamic UI elements.
    1.  **Ad Copy (`/ads/home-announcements`):** `Gemini` writes engaging promotional text for the home page banner.
    2.  **UI Themes (`/product/generate-theme`):** `Gemini` generates a unique CSS color palette for the user's profile page based on their username.
    3.  **Mascot (`/product/generate-mascot`):** `Gemini` generates a custom SVG mascot based on the search query theme.
*   **How we achieved it:** Each feature calls `Gemini` with a highly specific prompt requesting a structured output (JSON for ads, CSS variables for themes, SVG XML for the mascot).
*   **Fallback:** Each feature has a robust, deterministic fallback (e.g., pre-written ads, a hash-based color generator, a library of stock SVGs).

---

### Slide 8: AI Capability 8, 9: Smarter Search Internals

*   **What it is:** AI-powered features that work behind the scenes to improve search quality.
    1.  **AI Facets:** Automatically generates relevant search filters (e.g., for "gaming laptop", it suggests facets for "Brand", "RAM", "GPU").
    2.  **Synonym Expansion:** Automatically expands search queries to include synonyms (e.g., "bag" also searches for "backpack", "satchel").
*   **How we achieved it:**
    *   **Facets:** A backend heuristic analyzes the attributes of the top search results to find common, filterable properties.
    *   **Synonyms:** Managed via a `ProductSynonym` table in the database, ensuring consistent and relevant expansions.

---

### Slide 9: AI Capability 10, 11: Governance & Optimization

*   **What it is:** Tools for managing the AI systems themselves.
    1.  **Cost & Usage Tracking:** A dedicated dashboard to monitor `Gemini` token consumption, cost, and latency in real-time.
    2.  **Online Learning:** A feedback loop that logs user interactions (clicks, purchases) and uses that data to automatically fine-tune the AI reranking model's weights.
*   **How we achieved it:**
    *   **Tracking (`/ai-usage/summary`):** A custom middleware intercepts calls to Vertex AI, logs the token counts to the `ai_usage_logs` table, and calculates estimated cost.
    *   **Learning (`/analytics/log/interaction`):** User interactions are logged with context. A background job then updates the `ai_ranking_weights` table, which the search reranking function uses.

---

### Slide 10: Technical Architecture & Resilience

*   **Microservices:** The backend is composed of independent services (Product, Cart, User), with all AI logic centralized in the `product-service`.
*   **API-Driven:** A FastAPI backend provides REST APIs consumed by a React frontend.
*   **Resilience by Design:** **Every single AI feature has a non-AI fallback.** If a `Gemini` API call fails, times out, or returns unsafe content, the system gracefully degrades to a deterministic, rule-based alternative. This ensures 100% availability and a consistent user experience.

---

### Slide 11: Demo Paths

*   **Intent Search:** Home page search bar
*   **AI Collections:** `/aicollection`
*   **Recommendations:** Home page "Recommended for You"
*   **Generative Ads:** Home page banner
*   **Generative Themes:** `/mypage`
*   **Generative Mascot:** Search results page
*   **AI Cost Dashboard:** `/aicost`

---

### Slide 12: Q&A
