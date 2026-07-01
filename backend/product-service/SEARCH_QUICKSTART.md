# Product Search - Quick Start Guide

## What's Ready to Use

Complete product search system with:
- ✅ Advanced search with synonym expansion
- ✅ Multiple filters (category, brand, price, attributes, stock)
- ✅ 4 sorting options (relevance, price, rating, newest)
- ✅ Autocomplete suggestions
- ✅ Faceted search filters
- ✅ Multi-language support

---

## Quick Start (5 minutes)

### Step 1: Start Product Service
```bash
cd c:\Project\ai-shopping-platform\backend\product-service

# Activate venv (if not already)
.\.venv\Scripts\Activate.ps1

# Start the service
python -m uvicorn app.main:app --reload --port 8001
```

### Step 2: Seed Synonyms (Sample Data)
```bash
# In new terminal, same directory
cd backend\product-service
python scripts\seed_synonyms.py
```

Output:
```
✓ Synonym seeding complete!
  • Inserted: 60+ new synonyms
  • Total active: 60+ synonyms
```

### Step 3: Test Search (Copy-Paste Examples)

#### Basic Search
```bash
# Search for "chair"
curl "http://localhost:8001/api/v1/search/products?q=chair"

# Result: Products with title/brand/description containing:
# "chair", "seat", "stool", "armchair" (synonyms automatically included)
```

#### Search with Filters
```bash
# Search for sofa under $5000
curl "http://localhost:8001/api/v1/search/products?q=sofa&max_price=5000"

# Search for furniture by IKEA
curl "http://localhost:8001/api/v1/search/products?q=furniture&brand=IKEA"

# Search in stock only, sorted by price (low to high)
curl "http://localhost:8001/api/v1/search/products?q=bed&in_stock=true&sort_by=price_asc"
```

#### Autocomplete (Type-Ahead)
```bash
# Get suggestions as user types "chai"
curl "http://localhost:8001/api/v1/search/suggestions?q=chai"

# Response:
# {
#   "query": "chai",
#   "suggestions": ["chair", "chaise lounge", "chairs set"],
#   "count": 3
# }
```

#### See How Search Term Expands
```bash
# See all variations of "sofa"
curl "http://localhost:8001/api/v1/search/synonyms?term=sofa"

# Response:
# {
#   "original_term": "sofa",
#   "all_terms": ["sofa", "couch", "settee", "lounge", "divan"],
#   "synonym_count": 4
# }
```

#### Get Available Filters
```bash
# Get all available brands and price range
curl "http://localhost:8001/api/v1/search/filters"

# Get filters for current search
curl "http://localhost:8001/api/v1/search/filters?q=furniture"
```

---

## API Endpoints Summary

| Endpoint | Method | Purpose |
|---|---|---|
| `/api/v1/search/products` | GET | Search with filters |
| `/api/v1/search/suggestions` | GET | Autocomplete suggestions |
| `/api/v1/search/synonyms` | GET | See synonym expansion |
| `/api/v1/search/filters` | GET | Available filter options |

---

## Search Parameters Reference

### /api/v1/search/products Query Parameters

| Parameter | Type | Example | Purpose |
|---|---|---|---|
| `q` | string | `q=chair` | Search query (title, description, brand) |
| `category_id` | int | `category_id=5` | Filter by category |
| `brand` | string | `brand=IKEA` | Filter by brand |
| `attr_key` | string | `attr_key=color` | Filter by attribute key |
| `attr_value` | string | `attr_value=brown` | Filter by attribute value |
| `min_price` | float | `min_price=100` | Minimum price |
| `max_price` | float | `max_price=5000` | Maximum price |
| `in_stock` | boolean | `in_stock=true` | Only in-stock items |
| `sort_by` | string | `sort_by=price_asc` | Sort: relevance, price_asc, price_desc, newest, rating |
| `limit` | int | `limit=20` | Results per page (default 20, max 100) |
| `offset` | int | `offset=40` | Skip first N results (for pagination) |

---

## How Synonyms Work

When user searches for **"sofa"**:

1. **Normalize**: "sofa" → "sofa"
2. **Find synonyms**: Query `product_synonyms` table
   - Finds: ["couch", "settee", "lounge", "divan"]
3. **Search** in products table for ANY of these terms
4. **Score** results based on:
   - Title match: highest relevance
   - Brand match: medium relevance  
   - Description match: lower relevance
5. **Sort** by relevance score

Result: Users get better search results by finding related products!

---

## Synonym Examples (Pre-Seeded)

| Original | Synonyms |
|---|---|
| sofa | couch, settee, lounge, divan, sofa bed |
| chair | seat, stool, armchair, seating, dining chair |
| table | desk, counter, stand, coffee table |
| wood | wooden, timber, oak, pine |
| leather | genuine leather, faux leather |
| modern | contemporary, minimalist, sleek |
| comfortable | cozy, soft, cushioned |

---

## Test Workflow

### Test 1: Basic Search
```bash
curl "http://localhost:8001/api/v1/search/products?q=sofa&limit=5"
```
✓ Should return products with "sofa", "couch", "settee" in name/brand/description

### Test 2: Filter by Price
```bash
curl "http://localhost:8001/api/v1/search/products?q=furniture&min_price=1000&max_price=5000&limit=5"
```
✓ Should return only products between $1000-$5000

### Test 3: Sort by Rating
```bash
curl "http://localhost:8001/api/v1/search/products?q=chair&sort_by=rating&limit=5"
```
✓ Should return products sorted by highest rating first

### Test 4: Autocomplete
```bash
curl "http://localhost:8001/api/v1/search/suggestions?q=cha"
```
✓ Should suggest "chair", "chaise", etc.

### Test 5: See Synonym Expansion
```bash
curl "http://localhost:8001/api/v1/search/synonyms?term=chair"
```
✓ Should show how "chair" expands to related terms

---

## Common Search Patterns

### 1. Search + Filter by Brand
```bash
/api/v1/search/products?q=sofa&brand=IKEA
```

### 2. Budget Shopping
```bash
/api/v1/search/products?q=bed&min_price=5000&max_price=10000&sort_by=price_asc
```

### 3. Best Rated Items
```bash
/api/v1/search/products?q=furniture&sort_by=rating
```

### 4. New Arrivals
```bash
/api/v1/search/products?sort_by=newest&limit=20
```

### 5. In Stock Only
```bash
/api/v1/search/products?q=chair&in_stock=true
```

### 6. Search + Multiple Filters
```bash
/api/v1/search/products?q=sofa&brand=IKEA&max_price=5000&in_stock=true&sort_by=rating
```

---

## Troubleshooting

### Search returns no results
**Solution**: Check if synonyms are seeded
```bash
python scripts/seed_synonyms.py
```

### Want to see what synonyms exist
```bash
curl "http://localhost:8001/api/v1/search/synonyms?term=sofa"
```

### Autocomplete not returning suggestions
- Minimum 2 characters required
- Make sure products exist in database

### Want to add more synonyms
Edit `scripts/seed_synonyms.py`:
```python
"pillow": ["cushion", "bolster", "pillow case"],  # Add this
```

Then run:
```bash
python scripts/seed_synonyms.py
```

---

## Next Steps

1. ✅ **Test the search** using above examples
2. 🔄 **Add more synonyms** relevant to your products
3. 🎨 **Build frontend search UI** using these APIs
4. 📊 **Monitor search logs** to find missing synonyms
5. 🔧 **Customize synonyms** based on customer feedback

---

## Files Reference

| File | Purpose |
|---|---|
| `app/search.py` | Core search logic and functions |
| `app/routes/search_routes.py` | REST API endpoints |
| `scripts/seed_synonyms.py` | Sample data seeder |
| `SEARCH_IMPLEMENTATION.md` | Complete documentation |

---

## Need Help?

- 📖 Full docs: See `SEARCH_IMPLEMENTATION.md`
- 🔍 API docs: Visit http://localhost:8001/docs (Swagger UI)
- 💬 Try searching with different terms and filters
- 🛠️ Test each endpoint individually before combining

**Happy searching! 🎯**
