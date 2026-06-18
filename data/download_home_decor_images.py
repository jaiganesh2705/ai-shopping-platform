"""
Download high-resolution home-decor images and build manifest.

Output:
- data/images/home_decor/<segment>/...jpg
- data/home_decor_image_manifest.json

API key (one provider):
- UNSPLASH_ACCESS_KEY
- PEXELS_API_KEY
"""

import os
import json
import time
import argparse
from pathlib import Path

import requests
from tqdm import tqdm

BASE_DIR = Path(__file__).parent
IMAGE_ROOT = BASE_DIR / "images" / "home_decor"
MANIFEST_PATH = BASE_DIR / "home_decor_image_manifest.json"

SEGMENT_QUERIES = {
    "Living Room Decor": "living room decor interior design",
    "Bedroom Decor": "bedroom decor cozy interior",
    "Kitchen Decor": "kitchen decor modern kitchen",
    "Bathroom Decor": "bathroom decor luxury bathroom",
    "Outdoor Decor": "outdoor patio garden decor",
}


def slug(text: str) -> str:
    return text.lower().replace(" ", "_")


def fetch_unsplash(query: str, needed: int, key: str):
    items = []
    page = 1
    while len(items) < needed:
        per_page = min(30, needed - len(items))
        response = requests.get(
            "https://api.unsplash.com/search/photos",
            params={
                "query": query,
                "per_page": per_page,
                "page": page,
                "orientation": "landscape",
            },
            headers={"Authorization": f"Client-ID {key}"},
            timeout=20,
        )
        response.raise_for_status()
        data = response.json().get("results", [])
        if not data:
            break
        for photo in data:
            items.append({
                "id": photo["id"],
                "url": photo["urls"]["raw"] + "&w=1600&h=1200&fit=crop&q=85",
            })
        page += 1
        time.sleep(1.2)
    return items[:needed]


def fetch_pexels(query: str, needed: int, key: str):
    items = []
    page = 1
    while len(items) < needed:
        per_page = min(80, needed - len(items))
        response = requests.get(
            "https://api.pexels.com/v1/search",
            params={"query": query, "per_page": per_page, "page": page},
            headers={"Authorization": key},
            timeout=20,
        )
        response.raise_for_status()
        data = response.json().get("photos", [])
        if not data:
            break
        for photo in data:
            items.append({"id": str(photo["id"]), "url": photo["src"]["large2x"]})
        page += 1
        time.sleep(1.2)
    return items[:needed]


def download_file(url: str, destination: Path, session: requests.Session) -> bool:
    try:
        response = session.get(url, stream=True, timeout=30)
        response.raise_for_status()
        destination.parent.mkdir(parents=True, exist_ok=True)
        with open(destination, "wb") as handle:
            for chunk in response.iter_content(chunk_size=8192):
                handle.write(chunk)
        return True
    except Exception as exc:
        print(f"  WARN: failed {destination.name}: {exc}")
        return False


def main() -> None:
    parser = argparse.ArgumentParser(description="Download home-decor images")
    parser.add_argument("--source", choices=["unsplash", "pexels"], default="unsplash")
    parser.add_argument("--per-segment", type=int, default=100)
    args = parser.parse_args()

    if args.source == "unsplash":
        api_key = os.environ.get("UNSPLASH_ACCESS_KEY", "")
        if not api_key:
            raise SystemExit("Set UNSPLASH_ACCESS_KEY before running this script.")
    else:
        api_key = os.environ.get("PEXELS_API_KEY", "")
        if not api_key:
            raise SystemExit("Set PEXELS_API_KEY before running this script.")

    session = requests.Session()
    manifest = {}

    for segment, query in SEGMENT_QUERIES.items():
        folder = IMAGE_ROOT / slug(segment)
        folder.mkdir(parents=True, exist_ok=True)

        print(f"[{segment}] query={query}")
        if args.source == "unsplash":
            photos = fetch_unsplash(query, args.per_segment, api_key)
        else:
            photos = fetch_pexels(query, args.per_segment, api_key)

        saved = []
        for photo in tqdm(photos, unit="img", leave=False):
            target = folder / f"{photo['id']}.jpg"
            if target.exists() or download_file(photo["url"], target, session):
                saved.append(target.relative_to(BASE_DIR).as_posix())
            time.sleep(0.1)

        manifest[segment] = saved
        print(f"Saved {len(saved)} images -> {folder}")

    with open(MANIFEST_PATH, "w", encoding="utf-8") as output:
        json.dump(manifest, output, indent=2)

    total_images = sum(len(paths) for paths in manifest.values())
    print(f"Completed. Total images downloaded: {total_images}")
    print(f"Manifest: {MANIFEST_PATH}")


if __name__ == "__main__":
    main()

