#!/usr/bin/env python
"""Update product descriptions with furniture type keywords"""

from app.database import SessionLocal
from app.models import Product

db = SessionLocal()

# Mapping of category_id to furniture type keywords and descriptions
category_keywords = {
    2: ("Chair", "Comfortable seating furniture"),  # Sit & Relax
    3: ("Sofa", "Lounge seating furniture"),  # Lounge Living
    4: ("Bed", "Sleep furniture"),  # Dream Space
    5: ("Table", "Dining furniture"),  # Work & Dine
    7: ("Bed", "Sleep furniture"),  # Sleep & Comfort
    10: ("Dining Table", "Kitchen furniture"),  # Kitchen & Dining
    13: ("Cabinet", "Storage furniture"),  # Storage
    14: ("Shelf", "Storage furniture"),  # Organize Lite
    15: ("Shelf", "Storage furniture"),  # Declutter Hub
}

updates = 0

for category_id, (furniture_type, furniture_desc) in category_keywords.items():
    # Find products in this category
    products = db.query(Product).filter(Product.category_id == category_id).all()
    
    for product in products:
        if not product.description or furniture_type.lower() not in product.description.lower():
            # Update description to include furniture type keyword
            original_desc = product.description or ""
            product.description = f"{furniture_type} - {furniture_desc}. {original_desc}".strip()
            updates += 1
            print(f"✓ Updated product {product.id}: {product.title}")

# Commit changes
db.commit()
print(f"\n✓ Updated {updates} product descriptions with furniture type keywords")
print("\nNow searches like 'chair', 'sofa', 'bed', 'table', etc. will find relevant products!")
