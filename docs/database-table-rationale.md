# Database Table Design Rationale

## Purpose
This document explains why each table was added for the AI Shopping Platform and why the product synonyms table is important for multilingual chatbot search.

## Why These Tables Exist

### 1. User Management
- users:
Stores core account identity for signup, signin, and access control.
- user_sessions:
Tracks active and revoked sessions so signout can invalidate tokens safely.
- user_addresses:
Stores shipping and billing information for profile completeness and future checkout flows.

### 2. Product Management
- categories:
Supports navigation hierarchy and filterable product groups.
- products:
Core catalog table for SKU, price, stock, and status.
- product_images:
Supports multiple images and a primary image for product cards/details.
- product_attributes:
Stores structured features (for example material, size, use_case) to improve filtering and relevance.
- related_products:
Supports similar and complementary recommendations.
- product_reviews:
Provides rating and review signals for trust and ranking.

### 3. Search and Chatbot Support
- search_queries:
Captures search analytics (query, language, results shown) for tuning relevance.
- chat_sessions:
Preserves conversational context across turns for EN/JP chatbot experiences.

## Why product_synonyms Is Required

The product_synonyms table improves real-world search quality by mapping alternate words users actually type.

### Key Reasons
1. Users do not search by exact product titles.
Examples: moving box, carton box, packing box.

2. Multilingual matching needs explicit EN/JP mapping.
Examples: moveout, moving, 引越し, 段ボール.

3. Better chatbot recall for natural language queries.
Even with AI intent detection, synonym mapping catches more valid products.

4. Business-controlled relevance.
Priority and context fields let the team tune ranking by campaign/use case.

5. Lower AI cost and faster responses.
Database synonym pre-match can narrow candidate products before model ranking.

## Recommended Usage Pattern
1. Parse user query intent.
2. Match categories, attributes, and synonyms in database.
3. Retrieve candidate products.
4. Use AI model for ranking and response generation.
5. Return primary matches and similar products.

## Scope Notes
- For exact keyword-only search, this table can be deferred.
- For multilingual EN/JP plus chatbot search, this table is strongly recommended from day one.
