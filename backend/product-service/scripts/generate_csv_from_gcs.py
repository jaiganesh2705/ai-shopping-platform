#!/usr/bin/env python3
"""
Generate product metadata CSV from existing GCS images
Scans GCS bucket structure and creates CSV for ingestion

Usage:
  python generate_csv_from_gcs.py \
    --gcs-bucket cs-pcs-gcp-cr-10055-ecommerce-poc-assets \
    --output product_metadata_from_gcs.csv
"""

import os
import sys
import argparse
import csv
import logging
from google.cloud import storage
from pathlib import Path

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)

# Category mapping from GCS folder structure
CATEGORY_MAP = {
    'Furniture': 'furniture',
    'Sleep & Comfort': 'sleep-comfort',
    'Kitchen & Dining': 'kitchen-dining',
    'Home Decor': 'home-decor',
    'Daily Essentials': 'daily-essentials',
    'Specialty & Lifestyle': 'specialty-lifestyle',
}

SUBCATEGORY_MAP = {
    'Chairs': 'chairs',
    'Sofas & Armchairs': 'sofas-armchairs',
    'Beds & Mattresses': 'beds-mattresses',
    'Tables': 'tables',
    'Lighting': 'lighting',
    'Decoration': 'decoration',
    'Textiles': 'textiles',
    'Curtains & Blinds': 'curtains-blinds',
    'Kitchenware & Tableware': 'kitchenware-tableware',
    'Kitchens': 'kitchens',
    'Food & Beverages': 'food-beverages',
    'Laundry & Cleaning': 'laundry-cleaning',
    'Baby & Children': 'baby-children',
    'Outdoor & Living': 'outdoor-living',
    'Dream Space': 'beds-mattresses',
    'Sit & Relax': 'sofas-armchairs',
    'Lounge Living': 'sofas-armchairs',
    'Work & Dine': 'dining-tables',
    'Fresh Spaces': 'decoration',
    'Cozy Fabrics': 'textiles',
    'Light Control': 'lighting',
    'Cook & Serve': 'kitchenware-tableware',
    'Smart Kitchens': 'kitchens',
    'Organize Lite': 'storage-organization',
    'Bright Living': 'lighting',
    'Sleep & Comfort': 'textiles',
}

class GCSImageScanner:
    def __init__(self, bucket_name):
        self.client = storage.Client()
        self.bucket = self.client.bucket(bucket_name)
    
    def scan_images(self):
        """Scan GCS bucket and return structure"""
        images = {}
        
        blobs = self.client.list_blobs(self.bucket.name, prefix='')
        
        for blob in blobs:
            path = blob.name
            
            # Skip if not image
            if not path.lower().endswith(('.jpg', '.jpeg', '.png', '.gif', '.webp')):
                continue
            
            # Parse path: Category/Subcategory/Filename
            parts = Path(path).parts
            if len(parts) < 3:
                logger.warning(f"Skipping {path} - unexpected structure")
                continue
            
            category = parts[0]
            subcategory = parts[1]
            filename = parts[-1]
            
            # Generate SKU from filename (remove extension)
            sku = filename.rsplit('.', 1)[0]
            
            # Extract display order from filename if exists (usually at end)
            display_order = '1'
            if filename[0].isdigit():
                display_order = ''.join([c for c in filename if c.isdigit()]).zfill(2)[-2:]
                if not display_order:
                    display_order = '1'
            
            key = (category, subcategory, sku)
            if key not in images:
                images[key] = {
                    'category': category,
                    'subcategory': subcategory,
                    'sku': sku,
                    'files': []
                }
            
            images[key]['files'].append({
                'filename': filename,
                'gcs_path': path,
                'display_order': display_order
            })
        
        return images
    
    def generate_csv(self, output_path):
        """Generate CSV from scanned GCS images"""
        images = self.scan_images()
        
        rows = []
        for (category, subcategory, sku), data in images.items():
            category_slug = CATEGORY_MAP.get(category, category.lower().replace(' ', '-'))
            subcategory_slug = SUBCATEGORY_MAP.get(subcategory, subcategory.lower().replace(' ', '-'))
            
            # Sort files by display order
            sorted_files = sorted(data['files'], key=lambda x: int(x['display_order']))
            
            for idx, file_data in enumerate(sorted_files, 1):
                row = {
                    'category_slug': category_slug,
                    'subcategory_slug': subcategory_slug,
                    'sku': sku,
                    'title': ' '.join(sku.split('-')).title(),  # Generate title from SKU
                    'brand': 'Premium Brand',
                    'price': '5000',
                    'stock_qty': '50',
                    'color': 'Multi',
                    'size': 'Standard',
                    'material': 'Material',
                    'description': f'Product {sku} - Image {idx}',
                    'image_local_path': file_data['gcs_path'],  # Store GCS path directly
                    'is_primary': 'true' if idx == 1 else 'false',
                    'display_order': str(idx),
                    'source_url': '',
                    'notes': f'Imported from GCS on 2026-06-23'
                }
                rows.append(row)
        
        # Write CSV
        if rows:
            fieldnames = list(rows[0].keys())
            with open(output_path, 'w', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)
            
            logger.info(f"✅ CSV generated: {output_path}")
            logger.info(f"   Total rows: {len(rows)}")
            logger.info(f"   Total products: {len(set((r['sku']) for r in rows))}")
        else:
            logger.error("❌ No images found in GCS bucket")

def main():
    parser = argparse.ArgumentParser(description='Generate CSV from GCS images')
    parser.add_argument('--gcs-bucket', required=True, help='GCS bucket name')
    parser.add_argument('--output', default='product_metadata_from_gcs.csv', help='Output CSV file')
    
    args = parser.parse_args()
    
    scanner = GCSImageScanner(args.gcs_bucket)
    scanner.generate_csv(args.output)

if __name__ == '__main__':
    main()
