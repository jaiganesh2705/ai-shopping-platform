"""
SQLite-compatible category seeder.
Replaces seed_categories.sql (which uses PostgreSQL-only syntax).
Safe to run multiple times — skips existing slugs.

Usage:
    DATABASE_URL=sqlite:///./products.db python scripts/seed_categories.py
"""

import os
import sys

# Allow running from any directory
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import Base, Category

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./products.db")

CATEGORY_TREE = [
    {
        "name": "Furniture",
        "slug": "furniture",
        "sort_order": 1,
        "children": [
            {"name": "Sit & Relax",   "slug": "chairs",                    "sort_order": 1},
            {"name": "Lounge Living",  "slug": "sofas-armchairs",            "sort_order": 2},
            {"name": "Dream Space",    "slug": "beds-mattresses",            "sort_order": 3},
            {"name": "Work & Dine",    "slug": "tables-desks",               "sort_order": 4},
            {"name": "Fresh Spaces",   "slug": "bathroom-furniture-storage", "sort_order": 5},
        ],
    },
    {
        "name": "Sleep & Comfort",
        "slug": "bedding-soft-furnishings",
        "sort_order": 2,
        "children": [
            {"name": "Cozy Fabrics",  "slug": "textiles",        "sort_order": 1},
            {"name": "Light Control", "slug": "curtains-blinds", "sort_order": 2},
        ],
    },
    {
        "name": "Kitchen & Dining",
        "slug": "kitchen-dining",
        "sort_order": 3,
        "children": [
            {"name": "Cook & Serve",   "slug": "kitchenware-tableware", "sort_order": 1},
            {"name": "Smart Kitchens", "slug": "kitchens",              "sort_order": 2},
        ],
    },
    {
        "name": "Storage",
        "slug": "storage-organization",
        "sort_order": 4,
        "children": [
            {"name": "Organize Lite", "slug": "small-storage-organisers", "sort_order": 1},
            {"name": "Declutter Hub", "slug": "storage-organisation",     "sort_order": 2},
        ],
    },
    {
        "name": "Home Decor",
        "slug": "home-decor-interior-goods",
        "sort_order": 5,
        "children": [
            {"name": "Style & Decor",   "slug": "decoration",      "sort_order": 1},
            {"name": "Bright Living",   "slug": "lighting",        "sort_order": 2},
            {"name": "Improve & Build", "slug": "rugs-doormats",   "sort_order": 3},
        ],
    },
    {
        "name": "Everyday Essentials",
        "slug": "daily-essentials",
        "sort_order": 6,
        "children": [
            {"name": "Care & Clean",   "slug": "cleaning-laundry",  "sort_order": 1},
            {"name": "Gourmet Corner", "slug": "bathroom-textiles",  "sort_order": 2},
        ],
    },
    {
        "name": "Lifestyle",
        "slug": "specialty-lifestyle",
        "sort_order": 7,
        "children": [
            {"name": "Garden & Patio", "slug": "outdoor-garden", "sort_order": 1},
            {"name": "Little Ones",    "slug": "kids-baby",      "sort_order": 2},
            {"name": "Pet Essentials", "slug": "pet-supplies",   "sort_order": 3},
            {"name": "Festive Picks",  "slug": "festive",        "sort_order": 4},
        ],
    },
]


def seed(db):
    created_parents = 0
    created_children = 0

    for parent_data in CATEGORY_TREE:
        parent = db.query(Category).filter_by(slug=parent_data["slug"]).first()
        if not parent:
            parent = Category(
                parent_id=None,
                name=parent_data["name"],
                slug=parent_data["slug"],
                is_active=True,
                sort_order=parent_data["sort_order"],
            )
            db.add(parent)
            db.flush()
            created_parents += 1
            print(f"  + parent: {parent.name}")

        for child_data in parent_data.get("children", []):
            child = db.query(Category).filter_by(slug=child_data["slug"]).first()
            if not child:
                child = Category(
                    parent_id=parent.id,
                    name=child_data["name"],
                    slug=child_data["slug"],
                    is_active=True,
                    sort_order=child_data["sort_order"],
                )
                db.add(child)
                created_children += 1
                print(f"    + child:  {child.name}")

    db.commit()
    print(f"\nCategories seeded: {created_parents} parents, {created_children} children.")


def main():
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    db = SessionLocal()
    try:
        seed(db)
    finally:
        db.close()


if __name__ == "__main__":
    main()
