#!/usr/bin/env python
"""Debug search functionality"""

from app.database import SessionLocal
from app.search import search_products, normalize_search_term, get_synonym_variations
from app.models import Product
from sqlalchemy import func

db = SessionLocal()

# Test 1: Basic query
all_active = db.query(Product).filter(Product.is_active.is_(True)).count()
print(f"✓ Active products: {all_active}")

# Test 2: Check synonym variations
variations = get_synonym_variations(db, "chair", "en")
print(f"✓ Synonyms for 'chair': {variations}")

# Test 3: Run the search
products, total = search_products(db, search_term="chair", limit=5)
print(f"\n✓ Search for 'chair': {total} results")
for p in products[:3]:
    print(f"  - {p.id}: {p.title}")

# Test 4: Check if contains logic works
test_products = db.query(Product).filter(
    Product.is_active.is_(True),
    func.lower(Product.title).contains("chair")
).all()
print(f"\n✓ Direct contains check: {len(test_products)} products with 'chair' in title")
for p in test_products[:3]:
    print(f"  - {p.title}")

# Test 5: Check one random product
random_product = db.query(Product).first()
if random_product:
    print(f"\nSample product:")
    print(f"  ID: {random_product.id}")
    print(f"  Title: {random_product.title}")
    print(f"  Brand: {random_product.brand}")
    print(f"  Description: {random_product.description[:100] if random_product.description else 'N/A'}")
