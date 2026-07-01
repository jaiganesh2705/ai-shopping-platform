# How Product Synonyms Table Works

## 1. Database Structure

The `product_synonyms` table stores relationships between related search terms:

```sql
CREATE TABLE product_synonyms (
    id SERIAL PRIMARY KEY,
    term VARCHAR(100),              -- Original term (e.g., "chair")
    normalized_term VARCHAR(100),   -- Normalized version (e.g., "chair")
    synonym VARCHAR(100),           -- Related term (e.g., "seat", "stool", "armchair")
    language_code VARCHAR(10),      -- Language (e.g., "en", "ja")
    priority INT,                   -- Relevance priority
    context VARCHAR(255),           -- Context (e.g., "furniture")
    is_active BOOLEAN,              -- Whether to use in search
    created_at TIMESTAMP
);
```

## 2. Example Data

When you search for **"chair"**, the system finds:

```
term: "chair"
synonyms: ["seat", "stool", "armchair", "seating", "dining chair"]
```

## 3. How Search Works with Synonyms

### Step 1: Normalize the search term
```
User input: "CHAIR"
Normalized: "chair"
```

### Step 2: Get all synonym variations
```sql
SELECT synonym FROM product_synonyms 
WHERE normalized_term = "chair" AND is_active = true
-- Returns: ["seat", "stool", "armchair", "seating", "dining chair"]

Complete search terms: ["chair", "seat", "stool", "armchair", "seating", "dining chair"]
```

### Step 3: Search products using ALL variations
```sql
SELECT * FROM products 
WHERE is_active = true 
AND (
    LOWER(title) CONTAINS "chair" OR
    LOWER(description) CONTAINS "chair" OR
    LOWER(brand) CONTAINS "chair" OR
    
    LOWER(title) CONTAINS "seat" OR
    LOWER(description) CONTAINS "seat" OR
    LOWER(brand) CONTAINS "seat" OR
    
    ... (repeat for all other synonyms)
)
```

### Step 4: Score and rank results
```
Product 1: "Modern Sit & Relax Edition"
  - Description: "Chair - Comfortable seating furniture..."
  - Matches: "Chair" (exact) + "Comfortable" (not a synonym)
  - Score: 3.0 (title/desc match) + 2.0 (brand check) + featured boost
  - Relevance: HIGH

Product 4: "Modern Lounge Living Edition"
  - Description: "Sofa - Lounge seating furniture..."
  - Matches: "sofa" -> synonym "seating" 
  - Score: 2.5 (synonym match in description)
  - Relevance: MEDIUM
```

## 4. Real Example: Our Implementation

### Currently Seeded Synonyms (121 total):

**Furniture Types:**
- sofa → [couch, settee, lounge, divan, sofa bed]
- chair → [seat, stool, armchair, seating, dining chair]
- table → [desk, counter, furniture, stand, coffee table]
- bed → [cot, mattress, bunk, double bed, single bed]
- cabinet → [cupboard, storage, drawer, chest, wardrobe]
- shelf → [rack, storage, cabinet, shelving, unit]

**Materials:**
- wood → [wooden, timber, oak, pine, material]
- leather → [genuine leather, faux leather, leather upholstery]
- fabric → [cloth, textile, upholstery, cushion]
- metal → [steel, aluminum, iron, chrome]

**Styles:**
- modern → [contemporary, minimalist, modern design, sleek]
- classic → [traditional, vintage, timeless, elegant]
- rustic → [farmhouse, cottage, country, weathered]

**Colors:**
- brown → [chocolate, tan, beige, caramel]
- black → [dark, charcoal, ebony, midnight]
- white → [cream, ivory, off-white, light]
- red → [crimson, burgundy, scarlet, maroon]
- blue → [navy, sky blue, cobalt, royal blue]

**Features:**
- comfortable → [cozy, comfortable, soft, cushioned]
- spacious → [large, spacious, roomy, ample]
- compact → [small, compact, space-saving, foldable]
- durable → [sturdy, durable, long-lasting, solid]

**Japanese Terms:**
- ソファ (sofa) → [カウチ, リクライニング, ソファベッド]
- 椅子 (chair) → [チェア, 座席, ダイニングチェア]
- テーブル (table) → [机, デスク, コーヒーテーブル]
- etc.

## 5. Search Examples & Results

### Example 1: Search for "chair"
```
GET /api/v1/search/products?q=chair
Returns 6 results:
- 3 products with "Chair" keyword (Sit & Relax category)
- 3 products with "Sofa" keyword (because "sofa"→"seating"→"chair" connection)
```

### Example 2: Search for "sofa"
```
GET /api/v1/search/products?q=sofa
Returns products that contain:
- "sofa" in description
- OR "couch" (synonym) in description
- OR "settee", "lounge", "divan", "sofa bed" (other synonyms)
```

### Example 3: View all synonyms for a term
```
GET /api/v1/search/synonyms?term=sofa
Response:
{
  "original_term": "sofa",
  "normalized_term": "sofa",
  "all_terms": ["sofa", "couch", "settee", "lounge", "divan", "sofa bed"],
  "synonym_count": 6
}
```

### Example 4: Get suggestions while typing
```
GET /api/v1/search/suggestions?q=cha
Returns: ["Chair", "Chair - Comfortable seating furniture", ...]
```

## 6. Benefits of Product Synonyms

✅ **Better Search Coverage**: Users find products using different terminology
✅ **Natural Language**: Supports how people actually search (not just exact matches)
✅ **Multi-Language Support**: Same system works for Japanese, English, Spanish, etc.
✅ **Synonym Priority**: Can mark some synonyms as more relevant than others
✅ **Easy to Expand**: Add new synonyms without changing code
✅ **Context-Aware**: Can have different synonyms for different contexts

## 7. Current Search Implementation Flow

```
User searches: "comfortable modern sofa"
                    ↓
        Normalize: ["comfortable", "modern", "sofa"]
                    ↓
        Get synonyms for each:
        - comfortable → [cozy, soft, cushioned]
        - modern → [contemporary, minimalist, sleek]
        - sofa → [couch, settee, lounge, divan, sofa bed]
                    ↓
        Search products where:
        - Description/Title contains ANY of these terms
        - OR matches related terms
                    ↓
        Score by relevance:
        - Title matches (highest)
        - Description matches
        - Brand matches
        - Featured products boost
        - Rating boost
                    ↓
        Sort by relevance score
                    ↓
        Return paginated results
```

## 8. API Endpoints Using Synonyms

| Endpoint | Purpose |
|----------|---------|
| `GET /api/v1/search/products?q=...` | Full-text search with synonym expansion |
| `GET /api/v1/search/synonyms?term=...` | View all synonyms for a term |
| `GET /api/v1/search/suggestions?q=...` | Get autocomplete suggestions |
| `GET /api/v1/search/filters` | Get available filters (brands, price range) |

## 9. Adding New Synonyms

Execute: `python scripts/seed_synonyms.py`

Or manually insert:
```sql
INSERT INTO product_synonyms 
(term, normalized_term, synonym, language_code, is_active)
VALUES
('sofa', 'sofa', 'couch', 'en', true),
('sofa', 'sofa', 'settee', 'en', true),
('sofa', 'sofa', 'lounge', 'en', true);
```

## 10. Performance Notes

- Synonyms are indexed on `normalized_term` and `term` for fast lookups
- `is_active` flag allows turning off synonyms without deleting data
- Language-specific queries keep multi-language search fast
- Pagination prevents large result sets from slowing down

---

**Current Status**: ✅ All 121 synonyms seeded and working!
All 60 products have furniture type keywords for searchability.
