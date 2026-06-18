# AI Shopping Platform ER Diagram

```mermaid
erDiagram
    USERS {
        int id PK
        string name
        string email UK
        string password
        string phone
        boolean is_active
        boolean is_verified
        datetime last_login_at
        datetime created_at
        datetime updated_at
    }

    USER_SESSIONS {
        int id PK
        int user_id FK
        string token_hash UK
        string refresh_token_hash UK
        string ip_address
        string user_agent
        string device_type
        datetime expires_at
        boolean is_revoked
        datetime revoked_at
        datetime created_at
    }

    USER_ADDRESSES {
        int id PK
        int user_id FK
        string address_type
        string line1
        string line2
        string city
        string state
        string postal_code
        string country
        boolean is_default
        datetime created_at
        datetime updated_at
    }

    CATEGORIES {
        int id PK
        string name UK
        string slug UK
        string description
        int parent_category_id FK
        boolean is_active
        datetime created_at
        datetime updated_at
    }

    PRODUCTS {
        int id PK
        string sku UK
        string slug UK
        string name
        string description
        decimal price
        string currency
        int stock_quantity
        string stock_status
        boolean is_active
        int category_id FK
        datetime created_at
        datetime updated_at
    }

    PRODUCT_IMAGES {
        int id PK
        int product_id FK
        string image_url
        string alt_text
        int display_order
        boolean is_primary
        datetime created_at
    }

    PRODUCT_ATTRIBUTES {
        int id PK
        int product_id FK
        string attribute_key
        string value_en
        string value_ja
        datetime created_at
    }

    PRODUCT_SYNONYMS {
        int id PK
        int product_id FK
        string synonym_en
        string synonym_ja
        string context
        int priority
        datetime created_at
    }

    RELATED_PRODUCTS {
        int id PK
        int product_id FK
        int related_product_id FK
        string relationship_type
        decimal relevance_score
        datetime created_at
    }

    PRODUCT_REVIEWS {
        int id PK
        int product_id FK
        int user_id FK
        int rating
        string title
        string review_text
        boolean is_verified_purchase
        int helpful_count
        datetime created_at
        datetime updated_at
    }

    SEARCH_QUERIES {
        int id PK
        int user_id FK
        string query_text
        string language
        string category_detected
        string intent
        json product_ids_returned
        int result_count
        int user_selected_product_id FK
        datetime created_at
    }

    CHAT_SESSIONS {
        int id PK
        int user_id FK
        string session_token UK
        string language
        json context
        datetime created_at
        datetime ended_at
    }

    USERS ||--o{ USER_SESSIONS : has
    USERS ||--o{ USER_ADDRESSES : has
    USERS ||--o{ PRODUCT_REVIEWS : writes
    USERS ||--o{ SEARCH_QUERIES : performs
    USERS ||--o{ CHAT_SESSIONS : starts

    CATEGORIES ||--o{ PRODUCTS : contains
    CATEGORIES ||--o{ CATEGORIES : parent_of

    PRODUCTS ||--o{ PRODUCT_IMAGES : has
    PRODUCTS ||--o{ PRODUCT_ATTRIBUTES : has
    PRODUCTS ||--o{ PRODUCT_SYNONYMS : has
    PRODUCTS ||--o{ PRODUCT_REVIEWS : receives
    PRODUCTS ||--o{ SEARCH_QUERIES : selected_in

    PRODUCTS ||--o{ RELATED_PRODUCTS : source
    PRODUCTS ||--o{ RELATED_PRODUCTS : related
```

## Notes
- UK means unique key.
- `related_products` stores product-to-product relationships (alternative/complementary).
- `product_synonyms` supports multilingual and natural-language search matching.
- `search_queries` and `chat_sessions` support analytics and chatbot context continuity.
