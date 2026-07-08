#!/usr/bin/env python
"""Test search with real product keywords"""

from app.database import SessionLocal
from app.search import search_products

db = SessionLocal()

# Test with terms that actually exist in products
search_terms = ["sit", "lounge", "relax", "work", "dine", "modern"]

for term in search_terms:
    products, total = search_products(db, search_term=term, limit=3)
    print(f"Search '{term}': {total} results")
    for p in products[:2]:
        print(f"  - {p.title}")
    print()
