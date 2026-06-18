"""
Generate synthetic home-decor placeholder images using PIL.
Creates 500 diverse placeholder images (100 per home-decor segment).

Output:
- data/images/home_decor/<segment>/*.jpg
- data/home_decor_image_manifest.json
"""

from pathlib import Path
from PIL import Image, ImageDraw
import json
import random

BASE_DIR = Path(__file__).parent
IMAGE_ROOT = BASE_DIR / "images" / "home_decor"
MANIFEST_PATH = BASE_DIR / "home_decor_image_manifest.json"

SEGMENTS = {
    "Living Room Decor": ["beige", "brown", "cream", "taupe", "sage", "navy"],
    "Bedroom Decor": ["lavender", "blush", "white", "soft blue", "mint", "mauve"],
    "Kitchen Decor": ["white", "stainless", "navy", "butter", "sage", "charcoal"],
    "Bathroom Decor": ["white", "spa blue", "soft grey", "tile blue", "seafoam"],
    "Outdoor Decor": ["terracotta", "bronze", "forest green", "slate", "natural"],
}

COLOR_MAP = {
    "beige": "#F5E6D3",
    "brown": "#8B6F47",
    "cream": "#FFFDD0",
    "taupe": "#B38B6D",
    "sage": "#9DC183",
    "navy": "#000080",
    "lavender": "#E6D7F1",
    "blush": "#FFC0CB",
    "white": "#FFFFFF",
    "soft blue": "#ADD8E6",
    "mint": "#D4F4DD",
    "mauve": "#E0B0FF",
    "stainless": "#C0C0C0",
    "butter": "#FFFACD",
    "charcoal": "#36454F",
    "spa blue": "#7FDBDA",
    "soft grey": "#D3D3D3",
    "tile blue": "#5A9FD3",
    "seafoam": "#93E9BE",
    "terracotta": "#CD5C5C",
    "bronze": "#CD7F32",
    "forest green": "#228B22",
    "slate": "#708090",
    "natural": "#D2B48C",
}

PATTERNS = [
    "Geometric",
    "Minimalist",
    "Striped",
    "Solid",
    "Textured",
    "Modern",
    "Classic",
]


def hex_to_rgb(hex_color: str):
    hex_color = hex_color.lstrip("#")
    return tuple(int(hex_color[i : i + 2], 16) for i in (0, 2, 4))


def clamp_channel(value: int) -> int:
    return max(0, min(255, value))


def tint(rgb, delta: int):
    return tuple(clamp_channel(c + delta) for c in rgb)


def luminance(rgb) -> float:
    r, g, b = rgb
    return 0.299 * r + 0.587 * g + 0.114 * b


def pick_text_color(rgb):
    return (20, 20, 20, 235) if luminance(rgb) > 150 else (245, 245, 245, 235)


def apply_gradient_overlay(img: Image.Image, base_rgb):
    width, height = img.size
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)

    start = tint(base_rgb, 40)
    end = tint(base_rgb, -40)
    steps = 28
    for step in range(steps):
        y0 = int(height * step / steps)
        y1 = int(height * (step + 1) / steps)
        alpha = int(55 * (step / max(1, steps - 1)))
        mix = tuple(int(start[i] + (end[i] - start[i]) * step / max(1, steps - 1)) for i in range(3))
        d.rectangle([0, y0, width, y1], fill=mix + (alpha,))

    return Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")


def draw_pattern(draw: ImageDraw.ImageDraw, pattern: str, size, base_rgb):
    width, height = size
    strong = tint(base_rgb, -95)
    soft = tint(base_rgb, 70)

    if pattern == "Geometric":
        for x in range(0, width, 120):
            for y in range(0, height, 120):
                fill = strong + (80,) if ((x + y) // 120) % 2 == 0 else soft + (80,)
                draw.rectangle([x, y, x + 120, y + 120], fill=fill)

    elif pattern == "Striped":
        for x in range(-width, width, 60):
            draw.polygon([(x, 0), (x + 28, 0), (x + width, height), (x + width - 28, height)], fill=strong + (95,))

    elif pattern == "Textured":
        for _ in range(260):
            x = random.randint(0, width)
            y = random.randint(0, height)
            r = random.randint(8, 44)
            alpha = random.randint(35, 120)
            fill = strong + (alpha,) if random.random() > 0.5 else soft + (alpha,)
            draw.ellipse([x - r, y - r, x + r, y + r], fill=fill)

    elif pattern == "Minimalist":
        pad = 120
        draw.rectangle([pad, pad, width - pad, height - pad], outline=strong + (190,), width=16)
        draw.rectangle([pad + 42, pad + 42, width - pad - 42, height - pad - 42], outline=soft + (150,), width=8)

    elif pattern == "Modern":
        draw.rounded_rectangle([140, 220, width - 140, height - 220], radius=46, fill=strong + (75,))
        for _ in range(6):
            cx = random.randint(180, width - 180)
            cy = random.randint(260, height - 260)
            rr = random.randint(50, 130)
            draw.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=soft + (180,), width=9)

    elif pattern == "Classic":
        for i in range(16):
            inset = 20 + i * 14
            color = strong + (35,) if i % 2 == 0 else soft + (35,)
            draw.rectangle([inset, inset, width - inset, height - inset], outline=color, width=5)

    else:
        # Solid still gets decor accents so it never looks blank.
        draw.rounded_rectangle([90, 180, width - 90, height - 180], radius=36, fill=soft + (85,))
        draw.line([120, height // 2, width - 120, height // 2], fill=strong + (170,), width=12)


def draw_info_panel(draw: ImageDraw.ImageDraw, segment: str, color_name: str, pattern: str, size, base_rgb):
    width, height = size
    panel_h = 200
    panel_y0 = height - panel_h - 40
    panel_y1 = height - 40

    text_color = pick_text_color(base_rgb)
    panel_fill = (255, 255, 255, 160) if luminance(base_rgb) < 130 else (20, 20, 20, 150)

    draw.rounded_rectangle([50, panel_y0, width - 50, panel_y1], radius=24, fill=panel_fill, outline=text_color[:3] + (120,), width=3)

    # Use default font; compensate with repeated lines and strong contrast panel.
    draw.text((80, panel_y0 + 42), segment, fill=text_color)
    draw.text((80, panel_y0 + 92), f"Palette: {color_name.title()}   Style: {pattern}", fill=text_color)


def create_placeholder_image(segment: str, color_name: str, pattern: str, size: tuple = (1200, 1200)) -> Image.Image:
    base_rgb = hex_to_rgb(COLOR_MAP.get(color_name, "#CCCCCC"))

    img = Image.new("RGB", size, base_rgb)
    img = apply_gradient_overlay(img, base_rgb)

    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")

    draw_pattern(draw, pattern, size, base_rgb)
    draw_info_panel(draw, segment, color_name, pattern, size, base_rgb)

    return Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")


def generate():
    manifest = {}

    for segment, colors in SEGMENTS.items():
        folder = IMAGE_ROOT / segment.lower().replace(" ", "_")
        folder.mkdir(parents=True, exist_ok=True)

        paths = []
        for idx in range(100):
            color = random.choice(colors)
            pattern = random.choice(PATTERNS)

            img = create_placeholder_image(segment, color, pattern)
            filepath = folder / f"placeholder_{idx:03d}.jpg"
            img.save(filepath, "JPEG", quality=90)
            paths.append(filepath.relative_to(BASE_DIR).as_posix())

        manifest[segment] = paths
        print(f"Generated 100 images for {segment}")

    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    print(f"\nDone! Manifest: {MANIFEST_PATH}")
    print(f"Total images: {sum(len(v) for v in manifest.values())}")


if __name__ == "__main__":
    generate()
