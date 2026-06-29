#!/usr/bin/env python
"""Comprehensively update all product descriptions with furniture keywords"""

from app.database import SessionLocal
from app.models import Product, Category

db = SessionLocal()

# Mapping of category_id to furniture type keywords
category_furniture_map = {
    1: "Furniture",  # Furniture
    2: "Chair",  # Sit & Relax
    3: "Sofa",  # Lounge Living
    4: "Bed",  # Dream Space
    5: "Table",  # Work & Dine
    6: "Room",  # Fresh Spaces
    7: "Bed",  # Sleep & Comfort
    8: "Fabric",  # Cozy Fabrics
    9: "Lamp",  # Light Control
    10: "Dining Table",  # Kitchen & Dining
    11: "Kitchen",  # Cook & Serve
    12: "Kitchen",  # Smart Kitchens
    13: "Cabinet",  # Storage
    14: "Shelf",  # Organize Lite
    15: "Shelf",  # Declutter Hub
    16: "Decor",  # Home Decor
    17: "Decor",  # Style & Decor
    18: "Light",  # Bright Living
    19: "Tool",  # Improve & Build
    20: "Essential",  # Everyday Essentials
    21: "Clean",  # Care & Clean
    22: "Kitchen",  # Gourmet Corner
    23: "Lifestyle",  # Lifestyle
    24: "Garden",  # Garden & Patio
    25: "Kids",  # Little Ones
    26: "Pet",  # Pet Essentials
    27: "Festive",  # Festive Picks
}

updates = 0
skipped = 0

# Get all active products
products = db.query(Product).filter(Product.is_active.is_(True)).all()

for product in products:
    furniture_type = category_furniture_map.get(product.category_id, "Product")
    
    # Check if description already contains the furniture type
    if product.description and furniture_type.lower() in product.description.lower():
        skipped += 1
        continue
    
    # Update description
    original_desc = product.description or ""
    product.description = f"{furniture_type} - {original_desc}".strip()
    updates += 1
    print(f"✓ Updated: {product.title[:50]:50} -> {furniture_type}")

# Commit changes
db.commit()
print(f"\n" + "="*60)
print(f"✓ Comprehensively updated products!")
print(f"  • Updated: {updates} products")
print(f"  • Already had keywords: {skipped} products")
print(f"  • Total products: {len(products)}")
print(f"="*60)
