# Product Search Implementation Guide

## Overview

The product search system provides advanced search capabilities with synonym expansion, multiple filters, and relevance ranking. It uses the `product_synonyms` table to expand search queries and improve results.

## What's Implemented

### 1. **Search Service** (`app/search.py`)
Core search functions that handle:
- **Synonym expansion**: Automatically expands search terms using the `product_synonyms` table
- **Multi-field search**: Searches title, description, and brand
- **Advanced filtering**: Category, brand, price range, attributes, stock status
- **Sorting**: Relevance, price (asc/desc), newest, rating
- **Relevance scoring**: Calculates relevance based on field match location and product features
- **Autocomplete**: Suggests search terms as user types
- **Faceted filters**: Returns available filter options for current search

### 2. **Search Routes** (`app/routes/search_routes.py`)
REST API endpoints:

#### **GET /api/v1/search/products**
Full-featured product search

**Query Parameters:**
- `q` (optional): Search query (product name, brand, description)
- `category_id` (optional): Filter by category ID
- `brand` (optional): Filter by brand name
- `attr_key` (optional): Filter by attribute key (e.g., 'color')
- `attr_value` (optional): Filter by attribute value (e.g., 'red')
- `min_price` (optional): Minimum price
- `max_price` (optional): Maximum price
- `in_stock` (optional, default false): Only in-stock products
- `sort_by` (default 'relevance'): relevance, price_asc, price_desc, newest, rating
- `limit` (default 20, max 100): Results per page
- `offset` (default 0): Pagination offset

**Examples:**

```bash
# Simple search
curl "http://localhost:8001/api/v1/search/products?q=chair"

# Search with filters
curl "http://localhost:8001/api/v1/search/products?q=sofa&category_id=5&min_price=1000&max_price=5000"

# Search by attribute
curl "http://localhost:8001/api/v1/search/products?q=furniture&attr_key=color&attr_value=brown"

# Brand and price filter, sorted by price
curl "http://localhost:8001/api/v1/search/products?brand=IKEA&min_price=500&max_price=2000&sort_by=price_asc"

# In-stock items, sorted by rating
curl "http://localhost:8001/api/v1/search/products?q=bed&in_stock=true&sort_by=rating"
```

#### **GET /api/v1/search/suggestions**
Autocomplete suggestions

**Query Parameters:**
- `q` (required): Partial search term (min 2 chars)
- `limit` (optional, default 10, max 50): Max suggestions

**Example:**

```bash
# Get suggestions as user types
curl "http://localhost:8001/api/v1/search/suggestions?q=chai"
# Returns: ["chair", "chaise lounge", "chairs set", ...]
```

#### **GET /api/v1/search/synonyms**
Understand how search term is expanded

**Query Parameters:**
- `term` (required): Search term
- `language` (optional, default 'en'): Language code (en, ja, etc.)

**Example:**

```bash
# See all variations of "sofa"
curl "http://localhost:8001/api/v1/search/synonyms?term=sofa"
# Returns: {
#   "original_term": "sofa",
#   "normalized_term": "sofa",
#   "all_terms": ["sofa", "couch", "settee", "lounge"],
#   "synonym_count": 3
# }
```

#### **GET /api/v1/search/filters**
Get available filters for current search context

**Query Parameters:**
- `q` (optional): Current search query
- `category_id` (optional): Current category filter

**Example:**

```bash
# Get all available filters
curl "http://localhost:8001/api/v1/search/filters"

# Get filters for current search context
curl "http://localhost:8001/api/v1/search/filters?q=furniture&category_id=5"
```

## How Synonyms Work

### The `product_synonyms` Table

| Column | Type | Purpose |
|---|---|---|
| `id` | Integer | Primary key |
| `term` | String(150) | Original search term |
| `normalized_term` | String(150) | Normalized version (lowercase, no special chars) |
| `synonym` | String(150) | Alternative word/phrase |
| `language_code` | String(10) | Language (en, ja, etc.) |
| `priority` | Integer | Search order (100 default, higher = more relevant) |
| `context` | String(100) | Optional context (e.g., 'furniture', 'material') |
| `is_active` | Boolean | Enable/disable synonym |
| `created_at` | DateTime | Creation timestamp |

### Example Synonyms

```sql
-- Furniture synonyms
INSERT INTO product_synonyms (term, normalized_term, synonym, language_code, priority)
VALUES
  ('sofa', 'sofa', 'couch', 'en', 100),
  ('sofa', 'sofa', 'settee', 'en', 100),
  ('sofa', 'sofa', 'lounge', 'en', 95),
  ('chair', 'chair', 'seat', 'en', 100),
  ('chair', 'chair', 'stool', 'en', 90),
  ('table', 'table', 'desk', 'en', 85),
  ('bed', 'bed', 'cot', 'en', 100);

-- Japanese synonyms
INSERT INTO product_synonyms (term, normalized_term, synonym, language_code, priority)
VALUES
  ('ソファ', 'ソファ', 'カウチ', 'ja', 100),
  ('椅子', '椅子', '座席', 'ja', 100),
  ('テーブル', 'テーブル', '机', 'ja', 100);

-- Material synonyms
INSERT INTO product_synonyms (term, normalized_term, synonym, language_code, context)
VALUES
  ('wood', 'wood', 'wooden', 'en', 'material'),
  ('wood', 'wood', 'timber', 'en', 'material'),
  ('leather', 'leather', 'genuine leather', 'en', 'material'),
  ('cotton', 'cotton', 'cotton blend', 'en', 'material');
```

## Search Algorithm

When user searches for "sofa":

1. **Normalize term**: "sofa" → "sofa"
2. **Find synonyms**: Query `product_synonyms` where `normalized_term = 'sofa'`
   - Returns: ["couch", "settee", "lounge"]
3. **Build search query**: Search for ANY of ["sofa", "couch", "settee", "lounge"] in:
   - Product title (weight: 3.0)
   - Product description (weight: 1.0)
   - Product brand (weight: 2.0)
4. **Calculate relevance score**:
   - Title match at start: +3.0
   - Title match anywhere: +2.5
   - Brand match: +2.0
   - Description match: +1.0
   - Featured product: +0.5
   - Rating bonus: (rating_avg / 5.0)
5. **Sort results** by relevance score (descending)

## Setting Up Synonyms

### Option 1: Insert via SQL

```python
# Python script to seed synonyms
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.models import ProductSynonym

DATABASE_URL = "postgresql://user:password@localhost:5432/product_db"
engine = create_engine(DATABASE_URL)
Session = sessionmaker(bind=engine)
session = Session()

# Add synonyms
synonyms = [
    ProductSynonym(
        term="sofa",
        normalized_term="sofa",
        synonym="couch",
        language_code="en",
        priority=100
    ),
    ProductSynonym(
        term="sofa",
        normalized_term="sofa",
        synonym="settee",
        language_code="en",
        priority=100
    ),
    # ... more synonyms
]

session.add_all(synonyms)
session.commit()
session.close()
```

### Option 2: Create a Seeder Script

Create `backend/product-service/scripts/seed_synonyms.py`:

```python
#!/usr/bin/env python3
"""Seed product synonyms for search enhancement"""

import sys
from pathlib import Path

# Add app to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models import ProductSynonym

def seed_synonyms():
    db: Session = SessionLocal()
    
    try:
        # Clear existing synonyms (optional)
        # db.query(ProductSynonym).delete()
        # db.commit()
        
        # Define synonym groups
        synonym_groups = {
            "en": [
                # Furniture types
                ("sofa", "sofa", ["couch", "settee", "lounge"]),
                ("chair", "chair", ["seat", "stool", "armchair"]),
                ("table", "table", ["desk", "counter"]),
                ("bed", "bed", ["cot", "mattress", "bunk"]),
                ("shelf", "shelf", ["rack", "storage"]),
                
                # Materials
                ("wood", "wood", ["wooden", "timber", "oak"]),
                ("leather", "leather", ["genuine leather", "faux leather"]),
                ("fabric", "fabric", ["cloth", "textile"]),
                
                # Styles
                ("modern", "modern", ["contemporary", "minimalist"]),
                ("classic", "classic", ["traditional", "vintage"]),
                ("rustic", "rustic", ["farmhouse", "cottage"]),
            ],
            "ja": [
                ("ソファ", "ソファ", ["カウチ", "リクライニング"]),
                ("椅子", "椅子", ["チェア", "座席"]),
                ("テーブル", "テーブル", ["机", "デスク"]),
                ("ベッド", "ベッド", ["寝台", "マットレス"]),
            ]
        }
        
        for language_code, groups in synonym_groups.items():
            for term, normalized, synonyms in groups:
                for synonym in synonyms:
                    # Check if already exists
                    existing = (
                        db.query(ProductSynonym)
                        .filter(
                            ProductSynonym.normalized_term == normalized,
                            ProductSynonym.synonym == synonym,
                            ProductSynonym.language_code == language_code,
                        )
                        .first()
                    )
                    
                    if not existing:
                        record = ProductSynonym(
                            term=term,
                            normalized_term=normalized,
                            synonym=synonym,
                            language_code=language_code,
                            priority=100,
                            is_active=True,
                        )
                        db.add(record)
                        print(f"✓ Added: {term} ({language_code}) → {synonym}")
        
        db.commit()
        print("\n✓ Synonym seeding complete!")
        
    except Exception as e:
        db.rollback()
        print(f"✗ Error: {e}")
        raise
    finally:
        db.close()

if __name__ == "__main__":
    seed_synonyms()
```

Run it:
```bash
cd backend/product-service
python scripts/seed_synonyms.py
```

## Testing the Search

### 1. Test Basic Search

```bash
# Search for "chair"
curl "http://localhost:8001/api/v1/search/products?q=chair"

# If synonyms exist for "chair", results will also include products with:
# - "seat", "stool", "armchair" in title/description/brand
```

### 2. Test with Filters

```bash
# Search for furniture under $1000
curl "http://localhost:8001/api/v1/search/products?q=furniture&max_price=1000"

# Search for sofa by IKEA brand
curl "http://localhost:8001/api/v1/search/products?q=sofa&brand=IKEA"

# Search by attribute (e.g., color=brown)
curl "http://localhost:8001/api/v1/search/products?attr_key=color&attr_value=brown"
```

### 3. Test Autocomplete

```bash
# As user types "chai"
curl "http://localhost:8001/api/v1/search/suggestions?q=chai"
# Returns all terms matching "chai" (chair, chaise, etc.)
```

### 4. Test Synonym Expansion

```bash
# See how "sofa" will be expanded
curl "http://localhost:8001/api/v1/search/synonyms?term=sofa"
```

### 5. Test Available Filters

```bash
# Get all available brands, price range
curl "http://localhost:8001/api/v1/search/filters?q=furniture"
```

## Performance Considerations

### Indexes
The `product_synonyms` table has indexes on:
- `term`
- `normalized_term`
- `synonym`
- `language_code`

These ensure fast synonym lookups.

### Query Optimization
- Synonym lookups are cached at the request level
- Full-text search uses indexed columns
- Pagination prevents memory issues on large result sets

### For Large Catalogs
If you have >100K products:
1. Consider adding full-text search indexes:
   ```sql
   CREATE INDEX idx_products_title_gin ON products USING GIN(to_tsvector('english', title));
   ```

2. Implement search caching:
   ```python
   # In app/search.py
   from functools import lru_cache
   
   @lru_cache(maxsize=1000)
   def get_synonym_variations(search_term: str):
       # ... cached synonym lookups
   ```

## Frontend Integration Example

```javascript
// React example using the search API

import { useState, useEffect } from 'react';

function ProductSearch() {
  const [query, setQuery] = useState('');
  const [suggestions, setSuggestions] = useState([]);
  const [products, setProducts] = useState([]);
  const [filters, setFilters] = useState({});
  const [loading, setLoading] = useState(false);

  // Fetch suggestions as user types
  useEffect(() => {
    if (query.length < 2) {
      setSuggestions([]);
      return;
    }

    const timer = setTimeout(() => {
      fetch(`/api/v1/search/suggestions?q=${encodeURIComponent(query)}`)
        .then(r => r.json())
        .then(data => setSuggestions(data.suggestions));
    }, 300);

    return () => clearTimeout(timer);
  }, [query]);

  // Perform search
  const handleSearch = async () => {
    setLoading(true);
    const params = new URLSearchParams({
      q: query,
      limit: 20,
      sort_by: 'relevance',
    });

    const response = await fetch(`/api/v1/search/products?${params}`);
    const data = await response.json();
    setProducts(data.items);

    // Get available filters
    const filterResponse = await fetch(`/api/v1/search/filters?q=${encodeURIComponent(query)}`);
    const filterData = await filterResponse.json();
    setFilters(filterData);

    setLoading(false);
  };

  return (
    <div>
      <input
        type="text"
        placeholder="Search products..."
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        onKeyPress={(e) => e.key === 'Enter' && handleSearch()}
      />

      {/* Autocomplete suggestions */}
      {suggestions.length > 0 && (
        <ul className="suggestions">
          {suggestions.map((s) => (
            <li key={s} onClick={() => { setQuery(s); handleSearch(); }}>
              {s}
            </li>
          ))}
        </ul>
      )}

      {/* Available filters */}
      {filters.brands && (
        <div className="filters">
          <h3>Brands</h3>
          {filters.brands.map((b) => (
            <label key={b}>
              <input type="checkbox" /> {b}
            </label>
          ))}
        </div>
      )}

      {/* Search results */}
      {loading ? (
        <p>Loading...</p>
      ) : (
        <div className="products">
          {products.map((p) => (
            <ProductCard key={p.id} product={p} />
          ))}
        </div>
      )}
    </div>
  );
}
```

## Troubleshooting

### Search returns no results
1. Check if synonyms are populated:
   ```sql
   SELECT COUNT(*) FROM product_synonyms WHERE is_active = true;
   ```
2. Test synonym lookup:
   ```bash
   curl "http://localhost:8001/api/v1/search/synonyms?term=sofa"
   ```

### Autocomplete not working
1. Check if products exist:
   ```sql
   SELECT COUNT(*) FROM products WHERE is_active = true;
   ```
2. Verify minimum search length (2 chars required)

### Slow search performance
1. Check indexes:
   ```sql
   \d product_synonyms  -- Show all indexes
   ```
2. Run EXPLAIN ANALYZE:
   ```sql
   EXPLAIN ANALYZE
   SELECT * FROM products 
   WHERE is_active = true 
   AND (title ILIKE '%sofa%' OR description ILIKE '%sofa%');
   ```

## Next Steps

1. **Populate synonyms** with your product domain knowledge
2. **Test search** with various queries
3. **Integrate into frontend** search UI
4. **Monitor search queries** to identify missing synonyms
5. **Add analytics** to track popular searches and zero-result searches
