"""
Product Sample Data Generator
==============================
Generates 10,000 realistic e-commerce product records.

Image handling
--------------
If  data/image_manifest.json  exists (produced by download_images.py),
each product gets a real local image path from its matching category pool.
Otherwise a category-matched Unsplash URL is used (800x800, no API key needed).

Output
------
  data/products.csv
  data/products.json

Usage
-----
    # (optional) download real images first:
    python download_images.py

    # generate records:
    pip install faker
    python generate_products.py
"""

import json
import csv
import random
import uuid
from pathlib import Path
from collections import Counter
from datetime import datetime, timedelta
from faker import Faker

fake = Faker()

BASE_DIR      = Path(__file__).parent
MANIFEST_PATH = BASE_DIR / "image_manifest.json"

# -- Image pool ----------------------------------------------------------------

def load_image_pool() -> dict:
    """
    Load image manifest produced by download_images.py.
    Returns {category: [path, ...]} or empty dict (fallback to Unsplash URLs).
    """
    if MANIFEST_PATH.exists():
        with open(MANIFEST_PATH, encoding="utf-8") as f:
            pool = json.load(f)
        total = sum(len(v) for v in pool.values())
        print(f"  Image manifest loaded - {total} real images across {len(pool)} categories.")
        return pool
    print("  No image_manifest.json found - using Unsplash source URLs (800x800, category-matched).")
    print("  Tip: run  python download_images.py  first to download images locally.")
    return {}


_image_counters: dict = {}

def pick_image(category: str, pool: dict) -> str:
    """Round-robin assign an image from the category pool, or return an Unsplash URL."""
    images = pool.get(category, [])
    if not images:
        slug = category.lower().replace(" ", ",").replace("&", "")
        return f"https://source.unsplash.com/800x800/?{slug}"
    idx = _image_counters.get(category, 0) % len(images)
    _image_counters[category] = idx + 1
    return images[idx]


# -- Catalogue -----------------------------------------------------------------

CATEGORIES = {
    "Electronics": {
        "subcategories": ["Mobile Phones", "Laptops", "Tablets", "Headphones",
                          "Cameras", "Smart Watches", "Speakers", "TV & Monitors"],
        "brands": ["Samsung", "Apple", "Sony", "LG", "Dell", "HP", "Lenovo",
                   "Bose", "Xiaomi", "OnePlus"],
        "price_range": (999, 199999),
    },
    "Fashion": {
        "subcategories": ["Men's Clothing", "Women's Clothing", "Kids' Clothing",
                          "Footwear", "Bags & Wallets", "Watches", "Sunglasses"],
        "brands": ["Nike", "Adidas", "Puma", "Levi's", "H&M", "Zara",
                   "Fastrack", "Woodland", "Arrow", "UCB"],
        "price_range": (199, 24999),
    },
    "Home & Kitchen": {
        "subcategories": ["Cookware", "Storage & Organisation", "Bedding",
                          "Furniture", "Lighting", "Cleaning Supplies",
                          "Small Appliances", "Decor"],
        "brands": ["Prestige", "Philips", "Godrej", "Bosch", "IKEA",
                   "Nilkamal", "Milton", "Tupperware", "Pigeon", "Cello"],
        "price_range": (149, 49999),
    },
    "Beauty & Personal Care": {
        "subcategories": ["Skincare", "Hair Care", "Fragrances", "Makeup",
                          "Men's Grooming", "Baby Care", "Oral Care"],
        "brands": ["Loreal", "Nivea", "Dove", "Gillette", "Lakme",
                   "Mamaearth", "Himalaya", "Biotique", "WOW", "The Body Shop"],
        "price_range": (99, 9999),
    },
    "Sports & Outdoors": {
        "subcategories": ["Fitness Equipment", "Cricket", "Football",
                          "Badminton", "Cycling", "Yoga & Pilates",
                          "Swimming", "Running Gear"],
        "brands": ["Decathlon", "Nivia", "Cosco", "Yonex", "Sparx",
                   "Reebok", "Under Armour", "Wildcraft", "Quechua", "SG"],
        "price_range": (299, 39999),
    },
    "Books & Stationery": {
        "subcategories": ["Fiction", "Non-Fiction", "Academic", "Children's Books",
                          "Notebooks", "Art Supplies", "Office Supplies"],
        "brands": ["Penguin", "Harper Collins", "Oxford", "Classmate",
                   "Camlin", "Staedtler", "Parker", "Reynolds", "Natraj", "Faber-Castell"],
        "price_range": (49, 4999),
    },
    "Grocery & Gourmet": {
        "subcategories": ["Snacks", "Beverages", "Dairy", "Breakfast Cereals",
                          "Organic Foods", "Spices & Condiments", "Biscuits & Cookies"],
        "brands": ["Amul", "Nestle", "Britannia", "ITC", "Dabur",
                   "Patanjali", "Haldiram's", "Kissan", "MTR", "Maggi"],
        "price_range": (29, 2999),
    },
    "Toys & Games": {
        "subcategories": ["Board Games", "Action Figures", "Educational Toys",
                          "Building Blocks", "Remote Control", "Puzzles", "Dolls"],
        "brands": ["Lego", "Hasbro", "Mattel", "Fisher-Price", "Funskool",
                   "Hot Wheels", "Barbie", "Nerf", "Play-Doh", "Skillmatics"],
        "price_range": (199, 14999),
    },
    "Automotive": {
        "subcategories": ["Car Accessories", "Bike Accessories", "Tyres",
                          "Car Care", "Tools & Equipment", "GPS & Navigation"],
        "brands": ["Bosch", "3M", "Meguiar's", "Michelin", "JK Tyres",
                   "Garmin", "Vega", "Studds", "AutoSun", "Carmate"],
        "price_range": (199, 29999),
    },
    "Health & Wellness": {
        "subcategories": ["Vitamins & Supplements", "Medical Devices",
                          "Ayurveda", "Protein & Fitness", "Pain Relief",
                          "Diabetic Care", "Eye Care"],
        "brands": ["HealthKart", "Himalaya", "Patanjali", "Optimum Nutrition",
                   "Omron", "Dr. Morepen", "Abbott", "Centrum", "MuscleBlaze", "Endura"],
        "price_range": (99, 14999),
    },
}

RATINGS        = [3.0, 3.2, 3.5, 3.8, 4.0, 4.1, 4.2, 4.3, 4.4,
                  4.5, 4.6, 4.7, 4.8, 4.9, 5.0]
DISCOUNT_RANGE = (0, 70)
STOCK_RANGE    = (0, 5000)


# -- Helpers -------------------------------------------------------------------

def make_sku(category: str, idx: int) -> str:
    prefix = "".join(w[0] for w in category.replace("&", "and").split()).upper()
    return f"{prefix}-{str(idx).zfill(7)}"


def random_date(start_days_ago: int = 730) -> str:
    delta = timedelta(days=random.randint(0, start_days_ago))
    return (datetime.utcnow() - delta).strftime("%Y-%m-%dT%H:%M:%SZ")


def make_product(idx: int, pool: dict) -> dict:
    category    = random.choice(list(CATEGORIES.keys()))
    meta        = CATEGORIES[category]
    subcategory = random.choice(meta["subcategories"])
    brand       = random.choice(meta["brands"])

    low, high   = meta["price_range"]
    mrp         = round(random.uniform(low, high), 2)
    discount    = random.randint(*DISCOUNT_RANGE)
    price       = round(mrp * (1 - discount / 100), 2)

    rating       = random.choice(RATINGS)
    review_count = random.randint(0, 15000)
    stock        = random.randint(*STOCK_RANGE)
    is_active    = random.random() > 0.05

    adj   = random.choice(["Premium", "Ultra", "Pro", "Classic", "Smart",
                            "Lite", "Max", "Elite", "Plus", "Eco"])
    title = f"{brand} {adj} {subcategory} - {fake.color_name()} Edition"

    return {
        "product_id":   str(uuid.uuid4()),
        "sku":          make_sku(category, idx),
        "title":        title,
        "description":  fake.paragraph(nb_sentences=4),
        "category":     category,
        "subcategory":  subcategory,
        "brand":        brand,
        "mrp":          mrp,
        "price":        price,
        "discount_pct": discount,
        "currency":     "INR",
        "rating":       rating,
        "review_count": review_count,
        "stock":        stock,
        "is_active":    is_active,
        "image_url":    pick_image(category, pool),
        "created_at":   random_date(730),
        "updated_at":   random_date(30),
    }


# -- Main ----------------------------------------------------------------------

def generate(n: int = 10_000):
    print(f"Generating {n:,} product records ...")
    pool     = load_image_pool()
    products = [make_product(i + 1, pool) for i in range(n)]

    csv_path = BASE_DIR / "products.csv"
    fieldnames = list(products[0].keys())
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(products)
    print(f"  CSV  -> {csv_path}  ({n:,} rows)")

    json_path = BASE_DIR / "products.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(products, f, indent=2, ensure_ascii=False)
    print(f"  JSON -> {json_path}  ({n:,} records)")

    print("\n-- Category Distribution ------------------------------------------")
    counts = Counter(p["category"] for p in products)
    for cat, cnt in sorted(counts.items(), key=lambda x: -x[1]):
        bar = "#" * (cnt // 100)
        print(f"  {cat:<30} {cnt:>5}  {bar}")

    active = sum(1 for p in products if p["is_active"])
    print(f"\n  Active products : {active:,} / {n:,}")
    print("Done.")


if __name__ == "__main__":
    generate(10_000)
