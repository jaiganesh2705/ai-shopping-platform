"""
Product Image Downloader
========================
Downloads high-resolution product images from the Unsplash API
(or falls back to Pexels API) — one pool per category.

Strategy
--------
- Fetch 50 images per category  →  ~500 images total for 10 categories
- Products are assigned images from their matching category pool (round-robin)
- Images are saved to  data/images/<category_slug>/<filename>.jpg
- An image_manifest.json is written so generate_products.py can pick up paths

Requirements
------------
    pip install requests pillow tqdm

API Keys (free)
---------------
Unsplash : https://unsplash.com/developers  (create an app → copy Access Key)
Pexels   : https://www.pexels.com/api/      (sign up → copy API Key)

Set ONE of these before running:
    $env:UNSPLASH_ACCESS_KEY = "YOUR_KEY_HERE"   # PowerShell
    $env:PEXELS_API_KEY      = "YOUR_KEY_HERE"   # PowerShell

Usage
-----
    python download_images.py                     # uses Unsplash by default
    python download_images.py --source pexels     # use Pexels instead
    python download_images.py --per-category 80   # 80 images per category
"""

import os
import json
import time
import argparse
import requests
from pathlib import Path
from tqdm import tqdm

# ── Config ────────────────────────────────────────────────────────────────────

BASE_DIR   = Path(__file__).parent
IMAGES_DIR = BASE_DIR / "images"
MANIFEST   = BASE_DIR / "image_manifest.json"

# Map each product category → a concise Unsplash/Pexels search query
CATEGORY_QUERIES = {
    "Electronics":              "consumer electronics gadgets",
    "Fashion":                  "fashion clothing apparel",
    "Home & Kitchen":           "home kitchen appliances",
    "Beauty & Personal Care":   "beauty cosmetics skincare",
    "Sports & Outdoors":        "sports fitness outdoor",
    "Books & Stationery":       "books stationery office",
    "Grocery & Gourmet":        "grocery food gourmet",
    "Toys & Games":             "toys games children",
    "Automotive":               "car accessories automotive",
    "Health & Wellness":        "health wellness supplements",
}

IMAGE_SIZE  = (800, 800)   # width × height for Unsplash; Pexels uses "large"
RATE_LIMIT_PAUSE = 1.2     # seconds between API calls (stay within free-tier limits)


# ── Unsplash downloader ───────────────────────────────────────────────────────

def fetch_unsplash(query: str, per_page: int, access_key: str) -> list[dict]:
    """Return list of {id, url, photographer} dicts from Unsplash search."""
    results = []
    page = 1
    while len(results) < per_page:
        batch = min(30, per_page - len(results))   # Unsplash max = 30 per page
        resp = requests.get(
            "https://api.unsplash.com/search/photos",
            params={
                "query":    query,
                "per_page": batch,
                "page":     page,
                "orientation": "squarish",
            },
            headers={"Authorization": f"Client-ID {access_key}"},
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        photos = data.get("results", [])
        if not photos:
            break
        for p in photos:
            w, h = IMAGE_SIZE
            results.append({
                "id":           p["id"],
                "url":          p["urls"]["raw"] + f"&w={w}&h={h}&fit=crop&q=85",
                "photographer": p["user"]["name"],
            })
        page += 1
        time.sleep(RATE_LIMIT_PAUSE)
    return results[:per_page]


# ── Pexels downloader ─────────────────────────────────────────────────────────

def fetch_pexels(query: str, per_page: int, api_key: str) -> list[dict]:
    """Return list of {id, url, photographer} dicts from Pexels search."""
    results = []
    page = 1
    while len(results) < per_page:
        batch = min(80, per_page - len(results))   # Pexels max = 80 per page
        resp = requests.get(
            "https://api.pexels.com/v1/search",
            params={"query": query, "per_page": batch, "page": page},
            headers={"Authorization": api_key},
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        photos = data.get("photos", [])
        if not photos:
            break
        for p in photos:
            results.append({
                "id":           str(p["id"]),
                "url":          p["src"]["large2x"],   # ~1200×1800, high-res
                "photographer": p["photographer"],
            })
        page += 1
        time.sleep(RATE_LIMIT_PAUSE)
    return results[:per_page]


# ── Download a single image ───────────────────────────────────────────────────

def download_image(url: str, dest: Path, session: requests.Session) -> bool:
    try:
        resp = session.get(url, stream=True, timeout=30)
        resp.raise_for_status()
        dest.parent.mkdir(parents=True, exist_ok=True)
        with open(dest, "wb") as f:
            for chunk in resp.iter_content(chunk_size=8192):
                f.write(chunk)
        return True
    except Exception as exc:
        print(f"\n  [WARN] Failed {dest.name}: {exc}")
        return False


# ── Category slug helper ──────────────────────────────────────────────────────

def slug(name: str) -> str:
    return name.lower().replace(" ", "_").replace("&", "and")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Download product images")
    parser.add_argument("--source",       choices=["unsplash", "pexels"], default="unsplash")
    parser.add_argument("--per-category", type=int, default=50,
                        help="Number of images to download per category (default: 50)")
    args = parser.parse_args()

    # ── Validate API key ─────────────────────────────────────────────────────
    if args.source == "unsplash":
        api_key = os.environ.get("UNSPLASH_ACCESS_KEY", "")
        if not api_key:
            print("\nERROR: Set UNSPLASH_ACCESS_KEY environment variable first.")
            print("  Get a free key at https://unsplash.com/developers\n")
            raise SystemExit(1)
    else:
        api_key = os.environ.get("PEXELS_API_KEY", "")
        if not api_key:
            print("\nERROR: Set PEXELS_API_KEY environment variable first.")
            print("  Get a free key at https://www.pexels.com/api/\n")
            raise SystemExit(1)

    manifest = {}    # category → list of relative file paths
    session  = requests.Session()

    for category, query in CATEGORY_QUERIES.items():
        cat_slug = slug(category)
        cat_dir  = IMAGES_DIR / cat_slug
        cat_dir.mkdir(parents=True, exist_ok=True)

        print(f"\n[{category}]  query='{query}'")

        # ── Fetch metadata ───────────────────────────────────────────────────
        if args.source == "unsplash":
            photos = fetch_unsplash(query, args.per_category, api_key)
        else:
            photos = fetch_pexels(query, args.per_category, api_key)

        print(f"  Found {len(photos)} photos — downloading …")

        paths = []
        for photo in tqdm(photos, unit="img", leave=False):
            dest = cat_dir / f"{photo['id']}.jpg"
            if dest.exists():          # skip already-downloaded
                paths.append(str(dest.relative_to(BASE_DIR)))
                continue
            ok = download_image(photo["url"], dest, session)
            if ok:
                paths.append(str(dest.relative_to(BASE_DIR)))
            time.sleep(0.1)            # small pause between binary downloads

        manifest[category] = paths
        print(f"  Saved {len(paths)} images → {cat_dir}")

    # ── Write manifest ───────────────────────────────────────────────────────
    with open(MANIFEST, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    total = sum(len(v) for v in manifest.values())
    print(f"\nDone. {total} images saved.")
    print(f"Manifest written → {MANIFEST}")
    print("\nNext step: run  python generate_products.py  to assign images to products.")


if __name__ == "__main__":
    main()
