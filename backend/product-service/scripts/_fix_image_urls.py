import os
import urllib.parse
from sqlalchemy import create_engine, text

IMG_ROOT = r'C:\Project\cs-pcs-gcp-cr-10055-ecommerce-poc-assets'
BASE_URL = 'http://localhost:9000'

engine = create_engine('sqlite:///./products.db')

fallback_dir = os.path.join(IMG_ROOT, 'Storage', 'Organize Lite')
fallback = sorted([
    f for f in os.listdir(fallback_dir)
    if f.lower().endswith(('.jpg', '.webp', '.png'))
])

with engine.connect() as conn:
    # Fix Declutter Hub (empty local folder)
    missing = conn.execute(
        text('SELECT p.id FROM products p JOIN categories c ON c.id = p.category_id WHERE c.slug = :s'),
        {'s': 'storage-organisation'}
    ).fetchall()

    for idx, (pid,) in enumerate(missing):
        chosen = fallback[idx % len(fallback)]
        url = f'{BASE_URL}/Storage/Organize%20Lite/{urllib.parse.quote(chosen)}'
        conn.execute(
            text('UPDATE product_images SET image_url = :u WHERE product_id = :p'),
            {'u': url, 'p': pid}
        )

    conn.commit()
    print(f'Fixed {len(missing)} Declutter Hub products.')

    # Verify all 60 products now have local URLs
    total = conn.execute(text('SELECT COUNT(*) FROM product_images')).scalar()
    local = conn.execute(text("SELECT COUNT(*) FROM product_images WHERE image_url LIKE 'http://localhost%'")).scalar()
    gcs   = conn.execute(text("SELECT COUNT(*) FROM product_images WHERE image_url LIKE 'https://storage%'")).scalar()
    print(f'Total images: {total} | localhost: {local} | GCS remaining: {gcs}')
