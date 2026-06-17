# Product Service Database Schema

## Overview

The product-service uses 7 interdependent PostgreSQL tables to manage:
- Product catalog with hierarchical categories
- Product images stored in Google Cloud Storage
- Product attributes for filtering and search
- Product recommendations and relationships
- User reviews and ratings
- Multilingual search term mapping

---

## Table Structure & Relationships

```
┌─────────────────┐
│   categories    │  (Product hierarchy)
├─────────────────┤
│ id (PK)         │
│ parent_id (FK)  │──┐ (self-join: subcategories)
│ name            │  │
│ slug            │  │
│ is_active       │  │
└─────────────────┘  │
        ▲            │
        │            │
        │ FK         │
        │            │
┌─────────────────────────────┐
│      products               │  (Core product data)
├─────────────────────────────┤
│ id (PK)                     │
│ category_id (FK) ◄──────────┘
│ sku (unique)                │
│ title, price, stock_qty     │
│ rating, is_featured         │
└──┬──────────────┬───────────┘
   │              │
   │ FK           │ FK
   │              │
   ▼              ▼
┌──────────────────┐  ┌──────────────────┐
│ product_images   │  │product_attributes│
├──────────────────┤  ├──────────────────┤
│ id               │  │ id               │
│ product_id       │  │ product_id       │
│ image_url    ◄───┼──┤ attr_key (color, │
│ is_primary       │  │   size, etc)     │
│ display_order    │  │ attr_value       │
└──────────────────┘  └──────────────────┘

┌─────────────────────────────┐
│   related_products          │  (Recommendations)
├─────────────────────────────┤
│ product_id (FK) ──┐         │
│ related_product_id(FK) ◄────┤ (links to another product)
│ relation_type       │        │ (similar/complementary)
│ score              │        │ (confidence: 0.0-1.0)
└─────────────────────────────┘

┌─────────────────────────────┐
│   product_reviews           │  (User reviews)
├─────────────────────────────┤
│ product_id (FK)  ───┐       │
│ user_id (FK)     ───┼──────────► user-service.users
│ rating (1-5)        │       │
│ review_text         │       │
│ is_verified_purchase│       │
└─────────────────────────────┘

┌──────────────────────────────┐
│   product_synonyms           │  (Search optimization)
├──────────────────────────────┤
│ term (user search input)     │
│ normalized_term (standardized)
│ synonym (actual product name)│
│ language_code (en/ja)        │
│ priority (relevance weight)  │
└──────────────────────────────┘
```

---

## Table Definitions

### 1. **categories**
Hierarchical product categories with self-referencing for subcategories.

| Column | Type | Constraints | Purpose |
|--------|------|-------------|---------|
| id | BIGINT | PK | Category identifier |
| parent_id | BIGINT | FK(categories.id), nullable | Parent category (NULL = top-level) |
| name | VARCHAR(255) | NOT NULL | Category display name |
| slug | VARCHAR(255) | UNIQUE, NOT NULL | URL-friendly identifier |
| is_active | BOOLEAN | DEFAULT true | Enable/disable category |
| sort_order | INT | DEFAULT 0 | Display order in UI |
| created_at | TIMESTAMP | DEFAULT NOW() | Record creation time |
| updated_at | TIMESTAMP | DEFAULT NOW() | Last update time |

**Example:**
```
Electronics (id=1, parent_id=NULL)
├── Phones (id=2, parent_id=1)
│   ├── Android (id=3, parent_id=2)
│   └── iOS (id=4, parent_id=2)
└── Laptops (id=5, parent_id=1)
```

---

### 2. **products**
Core product catalog with pricing, stock, and ratings.

| Column | Type | Constraints | Purpose |
|--------|------|-------------|---------|
| id | BIGINT | PK | Product identifier |
| category_id | BIGINT | FK(categories.id), NOT NULL | Category assignment |
| sku | VARCHAR(100) | UNIQUE, NOT NULL | Stock Keeping Unit (barcode equivalent) |
| title | VARCHAR(255) | NOT NULL, indexed | Product name |
| brand | VARCHAR(100) | NOT NULL, indexed | Brand name |
| price | DECIMAL(10,2) | NOT NULL | Selling price |
| stock_qty | INT | DEFAULT 0 | Units in stock |
| is_active | BOOLEAN | DEFAULT true | Active in catalog |
| is_featured | BOOLEAN | DEFAULT false | Highlight on homepage |
| rating | DECIMAL(3,2) | DEFAULT 0.0 | Avg rating (0-5) |
| num_reviews | INT | DEFAULT 0 | Total review count |
| created_at | TIMESTAMP | DEFAULT NOW() | Record creation |
| updated_at | TIMESTAMP | DEFAULT NOW() | Last update |

**Indexes:** sku, title, brand (for fast product lookup and search)

---

### 3. **product_images**
Image metadata stored as URLs pointing to Google Cloud Storage.

| Column | Type | Constraints | Purpose |
|--------|------|-------------|---------|
| id | BIGINT | PK | Image identifier |
| product_id | BIGINT | FK(products.id), NOT NULL | Product reference |
| image_url | TEXT | NOT NULL | GCS URL (e.g., gs://bucket/products/101.jpg) |
| is_primary | BOOLEAN | DEFAULT false | Thumbnail for product list |
| display_order | INT | DEFAULT 0 | Gallery order (0=first) |
| alt_text | VARCHAR(255) | nullable | Accessibility description |
| created_at | TIMESTAMP | DEFAULT NOW() | Upload time |

**Example:**
```json
{
  "product_id": 101,
  "image_url": "gs://ai-shopping-bucket/products/101.jpg",
  "is_primary": true,
  "display_order": 0
}
```

**Unique Constraint:** (product_id, display_order) — ensures one primary image per product

---

### 4. **product_attributes**
Structured product features for filtering (e.g., size, color, material).

| Column | Type | Constraints | Purpose |
|--------|------|-------------|---------|
| id | BIGINT | PK | Attribute identifier |
| product_id | BIGINT | FK(products.id), NOT NULL | Product reference |
| attr_key | VARCHAR(50) | NOT NULL | Attribute name (e.g., "color") |
| attr_value | VARCHAR(255) | NOT NULL | Attribute value (e.g., "red") |
| attr_group | VARCHAR(50) | NOT NULL | Category for UI grouping |
| created_at | TIMESTAMP | DEFAULT NOW() | Record creation |

**Example:**
```json
[
  {"attr_key": "color", "attr_value": "red", "attr_group": "appearance"},
  {"attr_key": "size", "attr_value": "L", "attr_group": "dimensions"},
  {"attr_key": "material", "attr_value": "cotton", "attr_group": "composition"}
]
```

**Unique Constraint:** (product_id, attr_key, attr_value) — no duplicate attributes per product

---

### 5. **related_products**
Product recommendations and complementary items.

| Column | Type | Constraints | Purpose |
|--------|------|-------------|---------|
| id | BIGINT | PK | Relationship identifier |
| product_id | BIGINT | FK(products.id), NOT NULL | Primary product |
| related_product_id | BIGINT | FK(products.id), NOT NULL | Related product |
| relation_type | VARCHAR(50) | NOT NULL | "similar" or "complementary" |
| score | DECIMAL(3,2) | DEFAULT 0.5 | Confidence (0.0-1.0) |
| source | VARCHAR(50) | nullable | "ml_model" or "admin" |
| created_at | TIMESTAMP | DEFAULT NOW() | Record creation |

**Example:**
```
Nike Air Max (101) 
  ├─ related: Nike Air Max Plus (102) [similar, score=0.92]
  ├─ related: Shoe Cleaner (203) [complementary, score=0.87]
  └─ related: Socks (150) [complementary, score=0.75]
```

**Unique Constraint:** (product_id, related_product_id) — no duplicate relationships

---

### 6. **product_reviews**
User-generated reviews with verification and moderation.

| Column | Type | Constraints | Purpose |
|--------|------|-------------|---------|
| id | BIGINT | PK | Review identifier |
| product_id | BIGINT | FK(products.id), NOT NULL | Product reviewed |
| user_id | BIGINT | FK(user-service.users.id), NOT NULL | Reviewer |
| rating | INT | CHECK(1-5), NOT NULL | Star rating |
| review_text | TEXT | nullable | Review content |
| is_verified_purchase | BOOLEAN | DEFAULT false | Purchased before review |
| is_approved | BOOLEAN | DEFAULT false | Moderation status |
| helpful_count | INT | DEFAULT 0 | Upvote count |
| created_at | TIMESTAMP | DEFAULT NOW() | Review date |
| updated_at | TIMESTAMP | DEFAULT NOW() | Edit date |

**Index:** product_id, user_id (for query optimization)

---

### 7. **product_synonyms**
Multilingual search term mapping for product discoverability.

| Column | Type | Constraints | Purpose |
|--------|------|-------------|---------|
| id | BIGINT | PK | Synonym identifier |
| term | VARCHAR(255) | NOT NULL | User search input |
| normalized_term | VARCHAR(255) | NOT NULL, indexed | Standardized term (lowercase, no accents) |
| synonym | VARCHAR(255) | NOT NULL | Actual product name |
| language_code | VARCHAR(5) | NOT NULL | "en" or "ja" |
| priority | INT | DEFAULT 0 | Relevance weight (higher = better match) |
| context | VARCHAR(50) | nullable | Search context hint |
| created_at | TIMESTAMP | DEFAULT NOW() | Record creation |

**Example:**
```json
[
  {"term": "sneaker", "synonym": "Nike Air Max", "language_code": "en", "priority": 10},
  {"term": "スニーカー", "synonym": "Nike Air Max", "language_code": "ja", "priority": 9},
  {"term": "athletic shoe", "synonym": "Nike Air Max", "language_code": "en", "priority": 8}
]
```

**Unique Constraint:** (normalized_term, synonym, language_code) — no duplicate mappings

---

## Image Storage Architecture

### How Images are Stored

**Database only stores URLs**, not binary data:

```
product_images table:
┌─────────────────────────────────────────────────┐
│ id  │ product_id │ image_url                    │
├─────┼────────────┼──────────────────────────────┤
│ 1   │ 101        │ gs://bucket/products/101.jpg │
│ 2   │ 101        │ gs://bucket/products/101-2.  │
│ 3   │ 102        │ gs://bucket/products/102.png │
└─────────────────────────────────────────────────┘
            ↓
    Google Cloud Storage (GCS)
    gs://ai-shopping-bucket/
    ├── products/
    │   ├── 101.jpg          (1.2 MB)
    │   ├── 101-2.jpg        (1.8 MB)
    │   ├── 102.png          (2.3 MB)
    │   └── ...
```

### Workflow: Upload → Store → Retrieve

**Step 1: Upload image to GCS**
```bash
gsutil cp product-photo.jpg gs://ai-shopping-bucket/products/101.jpg
```

**Step 2: Store URL reference in database**
```python
# product-service/app/api/products.py
image_url = "gs://ai-shopping-bucket/products/101.jpg"
db.product_images.insert({
    product_id=101,
    image_url=image_url,
    is_primary=True,
    display_order=0
})
```

**Step 3: Frontend fetches and displays**
```python
# GET /api/v1/products/101/images
response = {
    "images": [
        {
            "id": 1,
            "image_url": "gs://ai-shopping-bucket/products/101.jpg",
            "is_primary": true
        }
    ]
}

# Frontend converts GCS URL to HTTPS for browser download
https://storage.googleapis.com/ai-shopping-bucket/products/101.jpg
```

### Benefits of GCS Integration

| Benefit | Why It Matters |
|---------|---------------|
| **Scalability** | Store unlimited images without DB bloat |
| **Performance** | CDN-friendly URLs for global fast delivery |
| **Separation** | Frontend downloads directly from GCS, bypasses product-service |
| **Versioning** | Keep old images, serve multiple versions |
| **Access Control** | Public/private/signed URLs for security |
| **Cost** | GCS cheaper than database storage per GB |

---

## Table Integration Examples

### Example 1: Show all red size-L shoes in stock

```sql
SELECT DISTINCT p.id, p.title, p.price, p.rating
FROM products p
  JOIN categories c ON p.category_id = c.id
  JOIN product_attributes pa ON p.id = pa.product_id
WHERE c.slug = 'shoes'
  AND EXISTS (
    SELECT 1 FROM product_attributes pa2 
    WHERE pa2.product_id = p.id 
      AND pa2.attr_key = 'color' 
      AND pa2.attr_value = 'red'
  )
  AND EXISTS (
    SELECT 1 FROM product_attributes pa3 
    WHERE pa3.product_id = p.id 
      AND pa3.attr_key = 'size' 
      AND pa3.attr_value = 'L'
  )
  AND p.stock_qty > 0
  AND p.is_active = true;
```

### Example 2: Fetch product with all details (images + attributes)

```python
# product-service API
GET /api/v1/products/101

response = {
  "id": 101,
  "title": "Nike Air Max",
  "price": 129.99,
  "rating": 4.5,
  "images": [
    {"id": 1, "image_url": "gs://...", "is_primary": true},
    {"id": 2, "image_url": "gs://...", "is_primary": false}
  ],
  "attributes": [
    {"key": "color", "value": "red"},
    {"key": "size", "value": "L"},
    {"key": "material", "value": "mesh"}
  ],
  "related_products": [
    {"id": 102, "title": "Nike Air Max Plus", "relation_type": "similar"}
  ],
  "reviews": [
    {"user_id": 5, "rating": 5, "text": "Great shoes!", "verified": true}
  ]
}
```

### Example 3: Multilingual search (EN + JA)

```sql
SELECT DISTINCT p.id, p.title, p.price
FROM products p
  JOIN product_synonyms ps ON p.title ILIKE '%' || ps.synonym || '%'
WHERE (ps.term = 'sneaker' OR ps.normalized_term = 'sneaker')
  AND ps.language_code = 'en'
ORDER BY ps.priority DESC, p.rating DESC;
```

---

## Cross-Service Dependencies

### user-service Integration
- `product_reviews.user_id` → references `user-service.users.id`
- Used for: author attribution, verified purchase check, user review history

```python
# When user leaves review:
POST /api/v1/products/101/reviews
{
  "user_id": 5,  # Must exist in user-service
  "rating": 5,
  "review_text": "Amazing product!",
  "is_verified_purchase": True
}
```

---

## Performance Considerations

### Indexes
- `categories.slug` — fast category lookup
- `products.sku` — unique product lookup
- `products.title` — product search
- `products.brand` — brand filtering
- `product_synonyms.normalized_term` — full-text search
- `product_reviews.product_id` — review aggregation
- `related_products.product_id` — recommendation fetch

### Query Optimization
1. **Avoid N+1:** Load images + attributes in single query
2. **Cache categories:** Rarely change, cache in Redis
3. **Async reviews:** Fetch reviews separately, don't block product load
4. **Pagination:** Always paginate product_synonyms and reviews

---

## Database Connection

### Environment Variables
```bash
DATABASE_URL=postgresql://ECOMMERCEPOC:password@psc-host:5432/product_db?sslmode=require
```

### Connection Pool (SQLAlchemy)
```python
# app/database.py
engine = create_engine(
    DATABASE_URL,
    pool_size=20,
    max_overflow=40,
    pool_pre_ping=True  # Verify connections before use
)
```

---

## Migration Management

### Alembic Tracking
```bash
# Current migration version
psql -d product_db -c "SELECT * FROM alembic_version;"

# Output:
version_num
───────────────────
20260617_0001
```

### Running Migrations
```bash
# On container startup (see Dockerfile CMD)
alembic -c alembic.ini upgrade head
```

---

## Schema Version: 1.0.0
- **Created:** June 17, 2026
- **Status:** Initial schema with 7 core tables
- **Migration:** 20260617_0001_product_service_initial_schema.py
