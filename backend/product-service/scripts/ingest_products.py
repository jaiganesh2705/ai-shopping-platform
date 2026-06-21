#!/usr/bin/env python3
"""
Product Image & Data Ingestion Script
File: backend/product-service/scripts/ingest_products.py

Usage:
  python ingest_products.py \
    --metadata-csv ./product_metadata_batch_2026-06-18.csv \
    --images-dir ./raw/ \
    --gcs-bucket ai-shopping-product-media \
    --batch-id 2026-06-18 \
    --uploaded-by "DataTeam1"

Requirements:
  pip install google-cloud-storage pillow pandas sqlalchemy psycopg2-binary python-dotenv
"""

import os
import sys
import json
import hashlib
import argparse
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Tuple, Optional
import csv

import pandas as pd
from PIL import Image
from google.cloud import storage
import sqlalchemy as sa
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s'
)
logger = logging.getLogger(__name__)

# Database connection
DATABASE_URL = os.getenv('DATABASE_URL', 'postgresql://user:password@localhost:5432/product_db')
engine = sa.create_engine(DATABASE_URL)
Session = sessionmaker(bind=engine)

# GCS client
gcs_client = storage.Client()

class ProductIngester:
    """Ingests products, images, and attributes from CSV and local images"""
    
    def __init__(self, metadata_csv: str, images_dir: str, gcs_bucket: str, 
                 batch_id: str, uploaded_by: str):
        self.metadata_csv = metadata_csv
        self.images_dir = Path(images_dir)
        self.bucket = gcs_client.bucket(gcs_bucket)
        self.batch_id = batch_id
        self.uploaded_by = uploaded_by
        
        self.session = Session()
        self.stats = {
            'categories_created': 0,
            'products_created': 0,
            'images_uploaded': 0,
            'attributes_created': 0,
            'errors': [],
            'skipped': []
        }
    
    def validate_csv(self) -> bool:
        """Validate CSV structure and required columns"""
        required_columns = [
            'category_slug', 'subcategory_slug', 'sku', 'title', 'brand',
            'price', 'stock_qty', 'image_local_path', 'is_primary',
            'display_order', 'source_url'
        ]
        
        try:
            df = pd.read_csv(self.metadata_csv)
            missing = [col for col in required_columns if col not in df.columns]
            if missing:
                logger.error(f"❌ Missing columns: {missing}")
                return False
            
            # Validate data types
            if not all(df['is_primary'].isin(['true', 'false', True, False])):
                logger.error("❌ is_primary must be true/false")
                return False
            
            # Check for duplicates
            duplicates = df[df.duplicated(subset=['category_slug', 'subcategory_slug', 'sku', 'display_order'])]['sku'].unique()
            if len(duplicates) > 0:
                logger.error(f"❌ Duplicate SKU/display_order: {duplicates}")
                return False
            
            logger.info(f"✓ CSV validation passed ({len(df)} rows)")
            return True
        
        except Exception as e:
            logger.error(f"❌ CSV validation failed: {e}")
            return False
    
    def ensure_categories(self, category_slug: str, subcategory_slug: str) -> Tuple[int, int]:
        """Ensure category and subcategory exist, return their IDs"""
        from sqlalchemy.sql import text
        
        # Check if main category exists
        result = self.session.execute(
            text("SELECT id FROM categories WHERE slug = :slug"),
            {'slug': category_slug}
        ).fetchone()
        
        if not result:
            # Create main category
            self.session.execute(
                text("""INSERT INTO categories (name, slug, is_active, created_at, updated_at)
                       VALUES (:name, :slug, true, NOW(), NOW())"""),
                {'name': category_slug.replace('-', ' ').title(), 'slug': category_slug}
            )
            result = self.session.execute(
                text("SELECT id FROM categories WHERE slug = :slug"),
                {'slug': category_slug}
            ).fetchone()
            self.stats['categories_created'] += 1
        
        category_id = result[0]
        
        # Check if subcategory exists
        result = self.session.execute(
            text("SELECT id FROM categories WHERE slug = :slug AND parent_id = :parent_id"),
            {'slug': subcategory_slug, 'parent_id': category_id}
        ).fetchone()
        
        if not result:
            # Create subcategory
            self.session.execute(
                text("""INSERT INTO categories (name, slug, parent_id, is_active, created_at, updated_at)
                       VALUES (:name, :slug, :parent_id, true, NOW(), NOW())"""),
                {'name': subcategory_slug.replace('-', ' ').title(), 'slug': subcategory_slug, 'parent_id': category_id}
            )
            result = self.session.execute(
                text("SELECT id FROM categories WHERE slug = :slug AND parent_id = :parent_id"),
                {'slug': subcategory_slug, 'parent_id': category_id}
            ).fetchone()
            self.stats['categories_created'] += 1
        
        subcategory_id = result[0]
        return category_id, subcategory_id
    
    def get_or_create_product(self, sku: str, title: str, brand: str, 
                              price: int, stock_qty: int, category_id: int, 
                              description: str = None) -> int:
        """Get or create product, return product ID"""
        from sqlalchemy.sql import text
        
        result = self.session.execute(
            text("SELECT id FROM products WHERE sku = :sku"),
            {'sku': sku}
        ).fetchone()
        
        if result:
            # Update existing product
            self.session.execute(
                text("""UPDATE products 
                       SET title = :title, brand = :brand, price = :price, 
                           stock_qty = :stock_qty, description = :description,
                           updated_at = NOW()
                       WHERE id = :id"""),
                {'title': title, 'brand': brand, 'price': price, 'stock_qty': stock_qty,
                 'description': description, 'id': result[0]}
            )
            return result[0]
        else:
            # Create new product
            self.session.execute(
                text("""INSERT INTO products (sku, title, brand, price, stock_qty, 
                                             category_id, is_active, is_featured, 
                                             description, created_at, updated_at)
                       VALUES (:sku, :title, :brand, :price, :stock_qty, :category_id,
                              true, false, :description, NOW(), NOW())"""),
                {'sku': sku, 'title': title, 'brand': brand, 'price': price,
                 'stock_qty': stock_qty, 'category_id': category_id, 'description': description}
            )
            result = self.session.execute(
                text("SELECT id FROM products WHERE sku = :sku"),
                {'sku': sku}
            ).fetchone()
            self.stats['products_created'] += 1
            return result[0]
    
    def upload_image_and_variants(self, local_path: str, sku: str, 
                                  category_slug: str, subcategory_slug: str,
                                  sequence: int) -> Dict:
        """Upload image to GCS and generate variants, return metadata"""
        local_file = Path(local_path)
        
        if not local_file.exists():
            raise FileNotFoundError(f"Image not found: {local_path}")
        
        # Read and hash original image
        with open(local_file, 'rb') as f:
            content = f.read()
            sha256_hash = hashlib.sha256(content).hexdigest()
        
        # Check for duplicates
        from sqlalchemy.sql import text
        dup_check = self.session.execute(
            text("SELECT id FROM product_images WHERE checksum_sha256 = :hash"),
            {'hash': sha256_hash}
        ).fetchone()
        
        if dup_check:
            logger.warning(f"⚠️  Duplicate image (SHA256: {sha256_hash}), skipping")
            return None
        
        # Open and prepare image
        img = Image.open(local_file)
        original_width, original_height = img.size
        
        # Get file size
        file_size = len(content)
        
        # Determine MIME type
        mime_type = img.format.lower() if img.format else 'jpeg'
        mime_type = f'image/{mime_type}'
        
        # Build object paths
        base_path = f"products/{category_slug}/{subcategory_slug}/{sku}"
        sequence_str = f"{sequence:03d}"  # 001, 002, 003, ...
        
        paths = {
            'original': (f"{base_path}/original/{sequence_str}.jpg", content),
            'thumbnail': (f"{base_path}/thumbnail/{sequence_str}.webp", None),  # Will generate
            'card': (f"{base_path}/card/{sequence_str}.webp", None),
            'large': (f"{base_path}/large/{sequence_str}.webp", None),
        }
        
        # Upload original
        blob = self.bucket.blob(paths['original'][0])
        blob.upload_from_string(content, content_type='image/jpeg')
        logger.info(f"✓ Uploaded original: {paths['original'][0]}")
        
        # Generate and upload variants
        variants = self._generate_variants(img, paths, sequence_str)
        
        return {
            'original_path': paths['original'][0],
            'thumbnail_path': variants.get('thumbnail'),
            'card_path': variants.get('card'),
            'large_path': variants.get('large'),
            'mime_type': mime_type,
            'width': original_width,
            'height': original_height,
            'file_size': file_size,
            'checksum': sha256_hash,
            'variants_generated': list(variants.keys())
        }
    
    def _generate_variants(self, img: Image.Image, paths: Dict, sequence: str) -> Dict:
        """Generate WebP variants at different sizes"""
        variants = {}
        
        # Thumbnail (200x200)
        thumb = img.copy()
        thumb.thumbnail((200, 200))
        thumb_bytes = self._image_to_bytes(thumb, 'webp', quality=75)
        blob = self.bucket.blob(paths['thumbnail'][0])
        blob.upload_from_string(thumb_bytes, content_type='image/webp')
        variants['thumbnail'] = paths['thumbnail'][0]
        logger.info(f"  ✓ Generated thumbnail: {paths['thumbnail'][0]}")
        
        # Card (400x400)
        card = img.copy()
        card.thumbnail((400, 400))
        card_bytes = self._image_to_bytes(card, 'webp', quality=80)
        blob = self.bucket.blob(paths['card'][0])
        blob.upload_from_string(card_bytes, content_type='image/webp')
        variants['card'] = paths['card'][0]
        logger.info(f"  ✓ Generated card: {paths['card'][0]}")
        
        # Large (800x800)
        large = img.copy()
        large.thumbnail((800, 800))
        large_bytes = self._image_to_bytes(large, 'webp', quality=85)
        blob = self.bucket.blob(paths['large'][0])
        blob.upload_from_string(large_bytes, content_type='image/webp')
        variants['large'] = paths['large'][0]
        logger.info(f"  ✓ Generated large: {paths['large'][0]}")
        
        return variants
    
    def _image_to_bytes(self, img: Image.Image, fmt: str, quality: int) -> bytes:
        """Convert PIL Image to bytes"""
        from io import BytesIO
        buf = BytesIO()
        img.save(buf, format=fmt.upper(), quality=quality, optimize=True)
        return buf.getvalue()
    
    def insert_image_row(self, product_id: int, image_url: str, is_primary: bool,
                        display_order: int, image_meta: Dict, source_url: str) -> None:
        """Insert product_images row"""
        from sqlalchemy.sql import text
        
        self.session.execute(
            text("""INSERT INTO product_images 
                   (product_id, image_url, is_primary, display_order, 
                    storage_bucket, object_path, mime_type, width, height,
                    file_size_bytes, checksum_sha256, source_url, source_license,
                    ingestion_batch_id, uploaded_by, has_thumbnail, has_card_variant,
                    has_large_variant, cdn_cache_ttl, created_at, updated_at)
                   VALUES (:product_id, :image_url, :is_primary, :display_order,
                          :storage_bucket, :object_path, :mime_type, :width, :height,
                          :file_size, :checksum, :source_url, :source_license,
                          :batch_id, :uploaded_by, true, true, true, 86400, NOW(), NOW())"""),
            {
                'product_id': product_id,
                'image_url': f"gs://{self.bucket.name}/{image_meta['original_path']}",
                'is_primary': is_primary,
                'display_order': display_order,
                'storage_bucket': self.bucket.name,
                'object_path': image_meta['original_path'],
                'mime_type': image_meta['mime_type'],
                'width': image_meta['width'],
                'height': image_meta['height'],
                'file_size': image_meta['file_size'],
                'checksum': image_meta['checksum'],
                'source_url': source_url,
                'source_license': 'Proprietary (Data Collection)',
                'batch_id': self.batch_id,
                'uploaded_by': self.uploaded_by
            }
        )
        self.stats['images_uploaded'] += 1
    
    def insert_attributes(self, product_id: int, color: str = None, size: str = None, 
                         material: str = None) -> None:
        """Insert product attributes"""
        from sqlalchemy.sql import text
        
        attributes = []
        if color:
            attributes.append(('color', color, 'appearance'))
        if size:
            attributes.append(('size', size, 'dimensions'))
        if material:
            attributes.append(('material', material, 'composition'))
        
        for attr_key, attr_value, attr_group in attributes:
            self.session.execute(
                text("""INSERT INTO product_attributes 
                       (product_id, attr_key, attr_value, attr_group, created_at)
                       VALUES (:product_id, :attr_key, :attr_value, :attr_group, NOW())"""),
                {'product_id': product_id, 'attr_key': attr_key, 'attr_value': attr_value,
                 'attr_group': attr_group}
            )
            self.stats['attributes_created'] += 1
    
    def run(self) -> Dict:
        """Execute full ingestion workflow"""
        try:
            # Validate CSV
            if not self.validate_csv():
                return self.stats
            
            # Read CSV
            df = pd.read_csv(self.metadata_csv)
            logger.info(f"\n📦 Starting ingestion of {len(df)} rows...")
            
            for idx, row in df.iterrows():
                try:
                    # Parse values
                    category_slug = row['category_slug'].strip()
                    subcategory_slug = row['subcategory_slug'].strip()
                    sku = row['sku'].strip().upper()
                    title = row['title'].strip()
                    brand = row['brand'].strip()
                    price = int(float(str(row['price']).replace('₹', '').replace(',', '')))
                    stock_qty = int(row['stock_qty'])
                    image_local_path = str(row['image_local_path']).strip()
                    is_primary = str(row['is_primary']).lower() == 'true'
                    display_order = int(row['display_order'])
                    source_url = str(row['source_url']).strip()
                    description = row.get('description', None)
                    color = row.get('color', None)
                    size = row.get('size', None)
                    material = row.get('material', None)
                    
                    # Ensure categories
                    category_id, subcategory_id = self.ensure_categories(category_slug, subcategory_slug)
                    
                    # Get or create product
                    product_id = self.get_or_create_product(
                        sku, title, brand, price, stock_qty, subcategory_id, description
                    )
                    
                    # Upload image
                    image_meta = self.upload_image_and_variants(
                        image_local_path, sku, category_slug, subcategory_slug, display_order
                    )
                    
                    if not image_meta:
                        self.stats['skipped'].append(f"Row {idx+2}: Duplicate image (SKU: {sku})")
                        continue
                    
                    # Insert image row
                    self.insert_image_row(
                        product_id, image_meta['original_path'], is_primary, display_order,
                        image_meta, source_url
                    )
                    
                    # Insert attributes
                    if any([color, size, material]):
                        self.insert_attributes(product_id, color, size, material)
                    
                    logger.info(f"✓ Row {idx+2}: {sku} - {title}")
                
                except Exception as e:
                    self.stats['errors'].append(f"Row {idx+2}: {str(e)}")
                    logger.error(f"❌ Row {idx+2} failed: {e}")
                    continue
            
            # Commit all changes
            self.session.commit()
            logger.info("\n✅ Ingestion completed successfully!")
            
            return self.stats
        
        except Exception as e:
            logger.error(f"\n❌ Ingestion failed: {e}")
            self.session.rollback()
            return self.stats
        
        finally:
            self.session.close()
    
    def print_report(self):
        """Print ingestion report"""
        print("\n" + "="*60)
        print("📊 INGESTION REPORT")
        print("="*60)
        print(f"Categories Created: {self.stats['categories_created']}")
        print(f"Products Created: {self.stats['products_created']}")
        print(f"Images Uploaded: {self.stats['images_uploaded']}")
        print(f"Attributes Created: {self.stats['attributes_created']}")
        print(f"Skipped Rows: {len(self.stats['skipped'])}")
        print(f"Errors: {len(self.stats['errors'])}")
        
        if self.stats['errors']:
            print("\n⚠️  ERRORS:")
            for error in self.stats['errors']:
                print(f"  - {error}")
        
        if self.stats['skipped']:
            print("\n⏭️  SKIPPED:")
            for skip in self.stats['skipped']:
                print(f"  - {skip}")
        
        print("="*60 + "\n")

def main():
    parser = argparse.ArgumentParser(description='Ingest products and images')
    parser.add_argument('--metadata-csv', required=True, help='Path to metadata CSV')
    parser.add_argument('--images-dir', required=True, help='Path to images directory')
    parser.add_argument('--gcs-bucket', default='ai-shopping-product-media', help='GCS bucket name')
    parser.add_argument('--batch-id', required=True, help='Batch identifier (e.g., 2026-06-18)')
    parser.add_argument('--uploaded-by', required=True, help='Uploader name/team')
    
    args = parser.parse_args()
    
    ingester = ProductIngester(
        metadata_csv=args.metadata_csv,
        images_dir=args.images_dir,
        gcs_bucket=args.gcs_bucket,
        batch_id=args.batch_id,
        uploaded_by=args.uploaded_by
    )
    
    ingester.run()
    ingester.print_report()

if __name__ == '__main__':
    main()
