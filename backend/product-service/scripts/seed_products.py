import os
import random
import re
from decimal import Decimal

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import Category, Product, ProductImage

DATABASE_URL = os.getenv('DATABASE_URL')
GCS_BASE_URL = os.getenv(
    'GCS_BASE_URL',
    'https://storage.googleapis.com/cs-pcs-gcp-cr-10055-ecommerce-poc-assets',
)

CATEGORY_PARENT_TO_GCS = {
    'Furniture': 'Furniture',
    'Home Decor': 'Home Decor',
    'Kitchen and Dining': 'Kitchen & Dining',
    'Storage': 'Storage',
    'Lifestyle': 'Lifestyle',
    'Everyday Essentials': 'Everyday Essentials',
    'Sleep and Comfort': 'Sleep & Comfort',
}

CHILD_TO_GCS = {
    'Bed': 'Bed',
    'Sofa': 'Sofa',
    'Home Appliances': 'Home Appliances',
    'Lighting': 'Lighting',
    'Curtains': 'Curtains',
    'Table': 'Table',
    'Mattress': 'Mattress',
    'Chair': 'Chair',
    'Cushions and Covers': 'Cushions & Covers',
    'Kitchen Tools and Cookware': 'Kitchen Tools & Cookware',
    'Carpets and Rugs': 'Carpets & Rugs',
    'Tableware and Cutlery': 'Tableware & Cutlery',
    'Daily Necessities': 'Care & Clean',
    'Baby and Kids Items': 'Baby & Kids Items',
    'Office Furniture': 'Office Furniture',
    'Outdoor and Travel Goods': 'Outdoor & Travel Goods',
    'Gardening Supplies': 'Gardening Supplies',
    'Laundry Supplies': 'Laundry Supplies',
    'Pet Supplies': 'Pet Supplies',
    'Beauty and Skin Care': 'Beauty & Skin Care',
    'Bath and Washroom Items': 'Bath & Washroom Items',
    'Cleaning Supplies': 'Cleaning Supplies',
    'Toilet Items': 'Toilet Items',
    'TV Stand and Living Room Storage': 'TV Stand and Living Room Storage',
    'Kitchen Storage': 'Kitchen Storage',
    'Kitchen Cabinet': 'Kitchen Cabinet',
    'Home Decor': 'Home Decor',
    'Bookshelf': 'Bookshelf',
}

ADJECTIVES = [
    'Premium', 'Modern', 'Comfort', 'Classic', 'Urban', 'Elegant', 'Compact', 'Daily',
]
NOUNS = [
    'Design', 'Collection', 'Series', 'Edition', 'Selection', 'Model', 'Style', 'Choice',
]


def encode_path_segment(segment: str) -> str:
    return segment.replace('&', '%26').replace(' ', '%20')


def build_image_url(parent_name: str, child_name: str, sku: str, title: str) -> str:
    parent_folder = CATEGORY_PARENT_TO_GCS.get(parent_name, parent_name)
    child_folder = CHILD_TO_GCS.get(child_name, child_name)
    safe_title = re.sub(r'[^A-Za-z0-9]+', '_', title).strip('_')
    filename = f'{sku}_{safe_title}.jpg'

    return '/'.join([
        GCS_BASE_URL.rstrip('/'),
        encode_path_segment(parent_folder),
        encode_path_segment(child_folder),
        encode_path_segment(filename),
    ])


def generate_title(category_name: str, index: int) -> str:
    adjective = ADJECTIVES[index % len(ADJECTIVES)]
    noun = NOUNS[(index * 3) % len(NOUNS)]
    normalized = category_name.replace(' and ', ' & ').replace('Items', '').strip()
    return f'{adjective} {normalized} {noun}'


def main():
    if not DATABASE_URL:
        raise ValueError('DATABASE_URL is required to run the seed script')

    engine = create_engine(DATABASE_URL)
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    db = SessionLocal()
    try:
        child_categories = (
            db.query(Category)
            .filter(Category.parent_id.isnot(None), Category.is_active.is_(True))
            .all()
        )

        products_created = 0

        for category in child_categories:
            parent = db.query(Category).filter(Category.id == category.parent_id).first()
            if not parent:
                continue

            for index in range(1, 4):
                sku = f"{category.slug.upper().replace('-', '')[:10]}-{index:03d}"
                existing = db.query(Product).filter(Product.sku == sku).first()
                if existing:
                    if not db.query(ProductImage).filter(ProductImage.product_id == existing.id).first():
                        title_for_file = existing.title or f'{category.name} Product {index}'
                        image_url = build_image_url(parent.name, category.name, sku, title_for_file)
                        db.add(ProductImage(
                            product_id=existing.id,
                            image_url=image_url,
                            alt_text=existing.title,
                            is_primary=True,
                            display_order=1,
                        ))
                    continue

                title = generate_title(category.name, index)
                description = (
                    f'{title} from {parent.name}. Designed for daily use with a practical and '
                    f'durable finish for modern homes.'
                )
                price_value = Decimal(random.randrange(999, 29999))
                compare_price = price_value + Decimal(random.randrange(200, 2400))

                product = Product(
                    category_id=category.id,
                    sku=sku,
                    title=title,
                    short_description=f'{title} - curated for {category.name.lower()}',
                    description=description,
                    brand='HomeDeco',
                    currency='INR',
                    price=price_value,
                    compare_at_price=compare_price,
                    stock_qty=random.randrange(8, 120),
                    is_active=True,
                    is_featured=(index == 1),
                    rating_avg=Decimal('4.2'),
                    rating_count=random.randrange(8, 160),
                )
                db.add(product)
                db.flush()

                image_url = build_image_url(parent.name, category.name, sku, title)
                db.add(ProductImage(
                    product_id=product.id,
                    image_url=image_url,
                    alt_text=title,
                    is_primary=True,
                    display_order=1,
                ))

                products_created += 1

        db.commit()
        print(f'Seed completed. New products created: {products_created}')
    finally:
        db.close()


if __name__ == '__main__':
    main()
