"""
Generate home-decor product sample data (default: 10,000 rows).

Output files:
- data/home_decor_products.csv
- data/home_decor_products.json

Optional image manifest source:
- data/home_decor_image_manifest.json (produced by download_home_decor_images.py)
"""

import csv
import json
import random
import uuid
from pathlib import Path
from datetime import datetime, timedelta
from collections import Counter

from faker import Faker

fake = Faker()
BASE_DIR = Path(__file__).parent
MANIFEST_PATH = BASE_DIR / "home_decor_image_manifest.json"

HOME_DECOR_CATALOG = {
    "Living Room Decor": {
        "subcategories": ["Wall Art", "Table Lamps", "Floor Lamps", "Throw Pillows", "Curtains", "Vases", "Rugs"],
        "brands": ["IKEA", "Home Centre", "Urban Ladder", "Nilkamal", "Pepperfry", "West Elm", "Muji"],
        "price_range": (299, 24999),
    },
    "Bedroom Decor": {
        "subcategories": ["Bedsheets", "Duvet Covers", "Bedside Lamps", "Mirror", "Wall Shelves", "Carpets"],
        "brands": ["D'Decor", "Spaces", "IKEA", "FabIndia", "HomeTown", "Bombay Dyeing"],
        "price_range": (249, 19999),
    },
    "Kitchen Decor": {
        "subcategories": ["Storage Jars", "Dinner Sets", "Cutlery Set", "Wall Rack", "Decorative Bowls", "Planters"],
        "brands": ["Milton", "Cello", "Borosil", "Tupperware", "IKEA", "Signoraware"],
        "price_range": (199, 14999),
    },
    "Bathroom Decor": {
        "subcategories": ["Shower Curtains", "Soap Dispensers", "Towel Holders", "Bathroom Rugs", "Storage Units"],
        "brands": ["IKEA", "Home Centre", "AmazonBasics", "Bathla", "Solimo"],
        "price_range": (149, 9999),
    },
    "Outdoor Decor": {
        "subcategories": ["Garden Lights", "Outdoor Planters", "Patio Furniture", "Wind Chimes", "Wall Lanterns"],
        "brands": ["Ugaoo", "IKEA", "TrustBasket", "Home Centre", "Philips"],
        "price_range": (299, 34999),
    },
}

RATINGS = [3.5, 3.8, 4.0, 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 4.8, 4.9, 5.0]
DISCOUNT_RANGE = (5, 65)
STOCK_RANGE = (0, 2000)


_image_counters = {}


def load_image_pool() -> dict:
    if MANIFEST_PATH.exists():
        with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def pick_image(category: str, pool: dict) -> str:
    images = pool.get(category, [])
    if not images:
        query = category.lower().replace(" ", ",")
        return f"https://source.unsplash.com/1200x1200/?home,decor,{query}"

    idx = _image_counters.get(category, 0) % len(images)
    _image_counters[category] = idx + 1
    return images[idx]


def make_sku(category: str, idx: int) -> str:
    prefix = "".join(part[0] for part in category.split()).upper()
    return f"HD-{prefix}-{idx:07d}"


def random_date(days_back: int) -> str:
    delta = timedelta(days=random.randint(0, days_back))
    return (datetime.utcnow() - delta).strftime("%Y-%m-%dT%H:%M:%SZ")


def make_product(index: int, image_pool: dict) -> dict:
    category = random.choice(list(HOME_DECOR_CATALOG.keys()))
    meta = HOME_DECOR_CATALOG[category]

    subcategory = random.choice(meta["subcategories"])
    brand = random.choice(meta["brands"])
    mrp = round(random.uniform(*meta["price_range"]), 2)
    discount_pct = random.randint(*DISCOUNT_RANGE)
    price = round(mrp * (1 - discount_pct / 100), 2)

    adjective = random.choice(["Premium", "Modern", "Minimal", "Luxury", "Classic", "Vintage", "Smart", "Elegant"])
    color = fake.color_name()

    return {
        "product_id": str(uuid.uuid4()),
        "sku": make_sku(category, index),
        "title": f"{brand} {adjective} {subcategory} - {color}",
        "description": fake.paragraph(nb_sentences=4),
        "category": "Home Decor",
        "segment": category,
        "subcategory": subcategory,
        "brand": brand,
        "mrp": mrp,
        "price": price,
        "discount_pct": discount_pct,
        "currency": "INR",
        "rating": random.choice(RATINGS),
        "review_count": random.randint(0, 12000),
        "stock": random.randint(*STOCK_RANGE),
        "is_active": random.random() > 0.03,
        "material": random.choice(["Wood", "Metal", "Ceramic", "Cotton", "Glass", "Bamboo", "Plastic", "Jute"]),
        "style": random.choice(["Modern", "Boho", "Scandinavian", "Rustic", "Industrial", "Minimalist"]),
        "image_url": pick_image(category, image_pool),
        "created_at": random_date(730),
        "updated_at": random_date(30),
    }


def generate(total: int = 10_000) -> None:
    print(f"Generating {total:,} home-decor products...")
    image_pool = load_image_pool()
    records = [make_product(i + 1, image_pool) for i in range(total)]

    csv_path = BASE_DIR / "home_decor_products.csv"
    json_path = BASE_DIR / "home_decor_products.json"

    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0].keys()))
        writer.writeheader()
        writer.writerows(records)

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)

    print(f"CSV  -> {csv_path}")
    print(f"JSON -> {json_path}")

    distribution = Counter(item["segment"] for item in records)
    print("\nSegment distribution:")
    for name, count in sorted(distribution.items(), key=lambda pair: pair[1], reverse=True):
        print(f"- {name}: {count}")


if __name__ == "__main__":
    generate(10_000)
