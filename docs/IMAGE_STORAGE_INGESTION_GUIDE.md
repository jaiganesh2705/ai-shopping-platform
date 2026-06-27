# Image Storage & Data Ingestion Guide
## Real Ecommerce Pattern for ai-shopping-platform

**Date:** June 18, 2026  
**Status:** Team Training Document  
**Audience:** Data Collection Team + Backend Engineers

---

## Part 1: GCS Bucket Structure (Real Ecommerce Pattern)

### 1.1 Bucket Setup
```
Bucket Name: ai-shopping-product-media
Location: us-central1 (or your region)
Storage Class: Standard (auto-converts to Nearline after 30 days)
Versioning: Enabled (track image history)
Lifecycle Policy: Delete raw/ folder after 90 days
```

### 1.2 Folder Hierarchy (Scalable for Future Categories)

**Rule:** Always use `category_slug/product_sku/image_type/sequence` structure

```
ai-shopping-product-media/
│
├── raw/                           (Temporary ingestion staging)
│   ├── furniture/
│   │   ├── chairs/
│   │   │   ├── CH-FUR-001/
│   │   │   │   ├── front.jpg
│   │   │   │   ├── side.jpg
│   │   │   │   └── detail.jpg
│   │   ├── sofas-armchairs/
│   │   │   ├── SF-FUR-0145/
│   │   │   │   ├── main.jpg
│   │   │   │   └── detail.jpg
│   │
│   ├── sleep-comfort/
│   │   ├── textiles/
│   │   │   ├── TX-BED-0022/
│   │   │       ├── product.jpg
│   │   │       └── fold.jpg
│   │
│   ├── kitchen-dining/
│   │   ├── kitchenware-tableware/
│   │   │   ├── KW-KIT-0089/
│   │   │       ├── hero.jpg
│   │   │       ├── closeup.jpg
│   │   │       └── in-use.jpg
│
├── products/                       (Final processed images)
│   ├── furniture/
│   │   ├── chairs/
│   │   │   ├── CH-FUR-001/
│   │   │   │   ├── original/
│   │   │   │   │   ├── 001.jpg      (Full resolution, sequence 1)
│   │   │   │   │   ├── 002.jpg      (Full resolution, sequence 2)
│   │   │   │   ├── thumbnail/
│   │   │   │   │   ├── 001.webp     (200x200px, sequence 1)
│   │   │   │   │   ├── 002.webp     (200x200px, sequence 2)
│   │   │   │   ├── card/
│   │   │   │   │   ├── 001.webp     (400x400px, listing page)
│   │   │   │   │   ├── 002.webp
│   │   │   │   ├── large/
│   │   │   │   │   ├── 001.webp     (800x800px, zoom view)
│   │   │   │   │   ├── 002.webp
│   │   │
│   │   ├── sofas-armchairs/
│   │   │   ├── SF-FUR-0145/
│   │   │   │   ├── original/
│   │   │   │   │   ├── 001.jpg
│   │   │   │   │   └── 002.jpg
│   │   │   │   ├── thumbnail/
│   │   │   │   ├── card/
│   │   │   │   ├── large/
│   │
│   ├── sleep-comfort/
│   │   ├── textiles/
│   │   │   ├── TX-BED-0022/
│   │   │   │   ├── original/
│   │   │   │   ├── thumbnail/
│   │   │   │   ├── card/
│   │   │   │   ├── large/
│   │
│   ├── kitchen-dining/
│   │   ├── kitchenware-tableware/
│   │   │   ├── KW-KIT-0089/
│   │   │   │   ├── original/
│   │   │   │   ├── thumbnail/
│   │   │   │   ├── card/
│   │   │   │   ├── large/
│   │
│   ├── home-decor/
│   ├── daily-essentials/
│   ├── specialty-lifestyle/
│
├── metadata/                       (Ingestion tracking)
│   ├── ingestion_2026-06-18.json
│   ├── ingestion_2026-06-19.json
│
└── archive/                        (Old products, images)
    ├── discontinued/
    └── seasonal/
```

### 1.3 Object Key Examples (URL Format)

**Frontend receives these URLs:**

```
Original (full resolution):
gs://ai-shopping-product-media/products/furniture/chairs/CH-FUR-001/original/001.jpg
→ Public HTTPS: https://storage.googleapis.com/ai-shopping-product-media/products/furniture/chairs/CH-FUR-001/original/001.jpg

Thumbnail (listing page):
gs://ai-shopping-product-media/products/furniture/chairs/CH-FUR-001/thumbnail/001.webp
→ Public HTTPS: https://storage.googleapis.com/ai-shopping-product-media/products/furniture/chairs/CH-FUR-001/thumbnail/001.webp

Card variant (grid view):
gs://ai-shopping-product-media/products/furniture/chairs/CH-FUR-001/card/001.webp
→ Public HTTPS: https://storage.googleapis.com/ai-shopping-product-media/products/furniture/chairs/CH-FUR-001/card/001.webp

Large (zoom):
gs://ai-shopping-product-media/products/furniture/chairs/CH-FUR-001/large/001.webp
→ Public HTTPS: https://storage.googleapis.com/ai-shopping-product-media/products/furniture/chairs/CH-FUR-001/large/001.webp
```

---

## Part 2: Enhanced product_images Schema

Your current schema works, but add these columns for **traceability, validation, and future features:**

### Recommended Column Additions

```sql
ALTER TABLE product_images ADD COLUMN (
  -- Storage & Access
  storage_bucket VARCHAR(255) NOT NULL DEFAULT 'ai-shopping-product-media',
  object_path TEXT NOT NULL,  -- gs://bucket/path (enables audit trail)
  
  -- Image Variants (for CDN/cache strategy)
  has_thumbnail BOOLEAN DEFAULT false,
  has_card_variant BOOLEAN DEFAULT false,
  has_large_variant BOOLEAN DEFAULT false,
  
  -- Validation & Metadata
  mime_type VARCHAR(50),  -- image/jpeg, image/webp
  width INT,
  height INT,
  file_size_bytes BIGINT,
  checksum_sha256 VARCHAR(64),  -- Prevents duplicate uploads
  
  -- Traceability (for auditing)
  source_url TEXT,  -- Original IKEA URL (if public)
  source_license VARCHAR(100),  -- Creative Commons, Proprietary, etc.
  ingestion_batch_id VARCHAR(100),  -- Batch identifier (date-based: 2026-06-18)
  uploaded_by VARCHAR(255),  -- Team member who uploaded
  
  -- Performance
  cdn_cache_ttl INT DEFAULT 86400,  -- 24 hours default
  
  UNIQUE(product_id, display_order, storage_bucket)
);

-- Indexes for performance
CREATE INDEX idx_product_images_batch ON product_images(ingestion_batch_id);
CREATE INDEX idx_product_images_source ON product_images(source_url);
CREATE INDEX idx_product_images_checksum ON product_images(checksum_sha256);
```

### Why These Columns?

| Column | Purpose | Benefit |
|--------|---------|---------|
| `storage_bucket` | Multi-bucket support (future: dev/prod buckets) | Scalability |
| `object_path` | Audit trail of what's stored where | Compliance |
| `has_*_variant` | Track processed variants | CDN/cache management |
| `mime_type` | Content negotiation (JPG vs WebP) | Performance |
| `width, height` | Image dimensions for responsive design | Frontend optimization |
| `file_size_bytes` | Quota tracking, billing | Cost management |
| `checksum_sha256` | Detect duplicate uploads | Data quality |
| `source_url` | Legal attribution, re-sync capability | Compliance |
| `source_license` | Usage rights (critical for IKEA images) | Legal protection |
| `ingestion_batch_id` | Track which batch this came from | QA & rollback |
| `uploaded_by` | Accountability | Audit trail |
| `cdn_cache_ttl` | Cache strategy per image | Performance tuning |

---

## Part 3: Metadata CSV Template (What Team Collects)

**File:** `product_metadata_batch_2026-06-18.csv`

Your team fills this out as they collect images. **This is the single source of truth.**

```csv
category_slug,subcategory_slug,sku,title,brand,price,stock_qty,color,size,material,description,image_local_path,is_primary,display_order,source_url,notes
furniture,chairs,CH-FUR-001,Nordic Dining Chair,ModernFurniture,₹12,500,20,White,Standard,Wood,"Minimalist design, perfect for modern homes",./raw/furniture/chairs/CH-FUR-001/front.jpg,true,1,https://www.ikea.com/in/en/p/...,Downloaded June 18
furniture,chairs,CH-FUR-001,Nordic Dining Chair,ModernFurniture,₹12,500,20,White,Standard,Wood,"Minimalist design, perfect for modern homes",./raw/furniture/chairs/CH-FUR-001/side.jpg,false,2,https://www.ikea.com/in/en/p/...,Side view
furniture,sofas-armchairs,SF-FUR-0145,Comfort Sofa 3-Seater,HomePlus,₹45,999,15,Gray,Large,Fabric,"Grey fabric, reclinable",./raw/furniture/sofas-armchairs/SF-FUR-0145/main.jpg,true,1,https://www.ikea.com/in/en/p/...,Main hero image
furniture,sofas-armchairs,SF-FUR-0145,Comfort Sofa 3-Seater,HomePlus,₹45,999,15,Gray,Large,Fabric,"Grey fabric, reclinable",./raw/furniture/sofas-armchairs/SF-FUR-0145/detail.jpg,false,2,https://www.ikea.com/in/en/p/...,Detail close-up
sleep-comfort,textiles,TX-BED-0022,Premium Cotton Bedsheet,TextileMax,₹2,500,50,White,King,100% Cotton,"Egyptian cotton, 400 thread count",./raw/sleep-comfort/textiles/TX-BED-0022/product.jpg,true,1,https://www.ikea.com/in/en/p/...,Product shot
sleep-comfort,textiles,TX-BED-0022,Premium Cotton Bedsheet,TextileMax,₹2,500,50,White,King,100% Cotton,"Egyptian cotton, 400 thread count",./raw/sleep-comfort/textiles/TX-BED-0022/fold.jpg,false,2,https://www.ikea.com/in/en/p/...,Folded view
kitchen-dining,kitchenware-tableware,KW-KIT-0089,Stainless Steel Dinner Set,KitchenBest,₹8,999,30,Silver,12-Piece,Stainless Steel,"Dishwasher safe, durable",./raw/kitchen-dining/kitchenware-tableware/KW-KIT-0089/hero.jpg,true,1,https://www.ikea.com/in/en/p/...,Hero image
kitchen-dining,kitchenware-tableware,KW-KIT-0089,Stainless Steel Dinner Set,KitchenBest,₹8,999,30,Silver,12-Piece,Stainless Steel,"Dishwasher safe, durable",./raw/kitchen-dining/kitchenware-tableware/KW-KIT-0089/closeup.jpg,false,2,https://www.ikea.com/in/en/p/...,Close-up of plates
kitchen-dining,kitchenware-tableware,KW-KIT-0089,Stainless Steel Dinner Set,KitchenBest,₹8,999,30,Silver,12-Piece,Stainless Steel,"Dishwasher safe, durable",./raw/kitchen-dining/kitchenware-tableware/KW-KIT-0089/in-use.jpg,false,3,https://www.ikea.com/in/en/p/...,In-table setting
```

### CSV Column Definitions

| Column | Required | Format | Notes |
|--------|----------|--------|-------|
| `category_slug` | ✅ | furniture, sleep-comfort, kitchen-dining, etc. | Must match categories.slug in Cloud SQL |
| `subcategory_slug` | ✅ | chairs, sofas-armchairs, textiles, kitchenware-tableware | Must match from your mapping table |
| `sku` | ✅ | CH-FUR-001 | UNIQUE per product, must match products.sku |
| `title` | ✅ | Nordic Dining Chair | Product display name |
| `brand` | ✅ | ModernFurniture | Brand name |
| `price` | ✅ | 12500 (in paise/smallest unit) | No currency symbol, numeric only |
| `stock_qty` | ✅ | 20 | Integer |
| `color` | ❌ | White, Gray, etc. | Optional, goes to product_attributes |
| `size` | ❌ | Standard, Large, King, 12-Piece | Optional, goes to product_attributes |
| `material` | ❌ | Wood, Fabric, Cotton, Stainless Steel | Optional, goes to product_attributes |
| `description` | ❌ | Long description text | Optional, can go to products.description (add column) |
| `image_local_path` | ✅ | ./raw/furniture/chairs/CH-FUR-001/front.jpg | Relative path on local team machine |
| `is_primary` | ✅ | true/false | Only ONE per SKU should be true |
| `display_order` | ✅ | 1, 2, 3, ... | Sequence for gallery view |
| `source_url` | ✅ | https://www.ikea.com/... | Where image came from (CRITICAL for legal) |
| `notes` | ❌ | Downloaded June 18, Side view | Team notes for QA |

---

## Part 4: Directory Structure on Team's Local Machine

```
data-collection-2026-06-18/
│
├── metadata.csv                (filled by team)
│
├── raw/
│   ├── furniture/
│   │   ├── chairs/
│   │   │   ├── CH-FUR-001/
│   │   │   │   ├── front.jpg
│   │   │   │   ├── side.jpg
│   │   │   │   └── detail.jpg
│   │   │   ├── CH-FUR-002/
│   │   │   ├── CH-FUR-003/
│   │   │
│   │   ├── sofas-armchairs/
│   │   │   ├── SF-FUR-0145/
│   │   │   │   ├── main.jpg
│   │   │   │   └── detail.jpg
│   │   │   ├── SF-FUR-0146/
│   │   │
│   │   ├── beds-mattresses/
│   │   │   ├── BD-FUR-0067/
│   │   │
│   │   └── tables-desks/
│   │       ├── TB-FUR-0234/
│   │
│   ├── sleep-comfort/
│   │   ├── textiles/
│   │   │   ├── TX-BED-0022/
│   │   │   │   ├── product.jpg
│   │   │   │   └── fold.jpg
│   │   │   ├── TX-BED-0023/
│   │   │
│   │   └── curtains-blinds/
│   │       ├── CB-BED-0112/
│   │
│   ├── kitchen-dining/
│   │   ├── kitchenware-tableware/
│   │   │   ├── KW-KIT-0089/
│   │   │   │   ├── hero.jpg
│   │   │   │   ├── closeup.jpg
│   │   │   │   └── in-use.jpg
│   │   │
│   │   └── kitchens/
│   │       ├── KT-KIT-0156/
│   │
│   ├── home-decor/
│   ├── daily-essentials/
│   └── specialty-lifestyle/
│
└── VALIDATION_REPORT.txt       (generated after ingestion)
```

---

## Part 5: Real Ecommerce Ingestion Workflow (Step-by-Step)

### Step 1: Team Prepares Data

**Checklist for data collection team:**

```
□ Create one folder per product SKU
□ Add 2-5 product images per SKU (front, side, detail, in-use, etc.)
□ Rename images as: 001.jpg, 002.jpg, 003.jpg, ... (sequential)
□ Fill in metadata.csv with all required fields
□ Verify folder structure matches: category_slug/subcategory_slug/sku/
□ Ensure no duplicate SKUs (check against metadata.csv)
□ Validate that is_primary=true appears only ONCE per SKU
□ Check that display_order is sequential (1, 2, 3, ...)
□ Confirm all image files exist (referenced in metadata.csv)
□ Verify source_url is complete and accessible
□ Test: read metadata.csv, check for missing columns
□ Create UPLOAD_DATE.txt file with date and team member name
□ Compress folder and send via secure channel (Google Drive, S3, etc.)
```

### Step 2: Backend Engineer Runs Ingestion Script

**The script:**
1. Validates CSV schema and values
2. Uploads raw images to GCS `raw/` folder
3. Generates WebP variants (thumbnail, card, large)
4. Uploads variants to GCS `products/` folder
5. Upserts categories and products in Cloud SQL
6. Inserts product_images rows
7. Inserts product_attributes rows
8. Generates ingestion report with success/error counts

(See Part 6 below for the actual Python script)

### Step 3: QA Verification

```sql
-- Check product counts by category
SELECT c.name, COUNT(p.id) as product_count
FROM products p
JOIN categories c ON p.category_id = c.id
WHERE p.created_at >= DATE(CURRENT_DATE)
GROUP BY c.id, c.name;

-- Check image counts
SELECT COUNT(*) as total_images, COUNT(DISTINCT product_id) as products_with_images
FROM product_images
WHERE created_at >= DATE(CURRENT_DATE);

-- Verify primary images exist
SELECT p.sku, COUNT(*) as primary_count
FROM products p
JOIN product_images pi ON p.id = pi.product_id
WHERE pi.is_primary = true
GROUP BY p.id, p.sku
HAVING COUNT(*) != 1;  -- Should return 0 rows (each SKU has exactly 1 primary)
```

### Step 4: API Tests

```bash
# Get product with images
curl http://localhost:8000/api/v1/products/CH-FUR-001

# Should return:
{
  "id": 101,
  "sku": "CH-FUR-001",
  "title": "Nordic Dining Chair",
  "price": 12500,
  "images": [
    {
      "id": 201,
      "image_url": "https://storage.googleapis.com/ai-shopping-product-media/products/furniture/chairs/CH-FUR-001/card/001.webp",
      "is_primary": true,
      "display_order": 1
    },
    {
      "id": 202,
      "image_url": "https://storage.googleapis.com/ai-shopping-product-media/products/furniture/chairs/CH-FUR-001/card/002.webp",
      "is_primary": false,
      "display_order": 2
    }
  ],
  "attributes": [
    {"key": "color", "value": "White"},
    {"key": "material", "value": "Wood"}
  ]
}
```

---

## Part 6: Database Schema Updates (SQL)

```sql
-- Add description to products (optional but recommended)
ALTER TABLE products ADD COLUMN (
  description TEXT
);

-- Enhanced product_images
ALTER TABLE product_images ADD COLUMN (
  storage_bucket VARCHAR(255) NOT NULL DEFAULT 'ai-shopping-product-media',
  object_path TEXT NOT NULL,
  has_thumbnail BOOLEAN DEFAULT false,
  has_card_variant BOOLEAN DEFAULT false,
  has_large_variant BOOLEAN DEFAULT false,
  mime_type VARCHAR(50),
  width INT,
  height INT,
  file_size_bytes BIGINT,
  checksum_sha256 VARCHAR(64),
  source_url TEXT,
  source_license VARCHAR(100),
  ingestion_batch_id VARCHAR(100),
  uploaded_by VARCHAR(255),
  cdn_cache_ttl INT DEFAULT 86400,
  UNIQUE(product_id, display_order, storage_bucket)
);

CREATE INDEX idx_product_images_batch ON product_images(ingestion_batch_id);
CREATE INDEX idx_product_images_checksum ON product_images(checksum_sha256);
CREATE INDEX idx_product_images_source ON product_images(source_url);

-- Add product_attributes if not exists (for color, size, material)
-- Already in your schema, so no changes needed
```

---

## Part 7: Team Training Checklist

### For Data Collection Team

**Before You Start:**
```
□ Understand category hierarchy (furniture > chairs, sofas, etc.)
□ Know the SKU format: AB-CAT-NNNN
  - AB: Category code (CH=chairs, SF=sofas, TX=textiles, etc.)
  - CAT: Category type (FUR=furniture, BED=bedding, KIT=kitchen)
  - NNNN: Sequential number (0001, 0002, ...)
  
□ Create folder EXACTLY as: category_slug/subcategory_slug/sku/
  Example: furniture/chairs/CH-FUR-001/
  
□ One SKU = One product (even if multiple colors, create separate SKU)
□ One CSV row per IMAGE (not per product)
□ is_primary=true ONLY for the first image per SKU
□ display_order must be sequential (1, 2, 3, ...) within each SKU
□ Image names must be: 001.jpg, 002.jpg, 003.jpg (sequential, zero-padded)
□ Store source_url (CRITICAL for legal compliance with IKEA images)
```

**While Collecting:**
```
□ Take 3-5 photos per product (hero, side, detail, in-use, etc.)
□ Use consistent lighting and white background (if possible)
□ Ensure image quality ≥ 2MP (2048x2048 minimum)
□ Compress to ~1-2 MB per image (JPG 85% quality)
□ Fill CSV as you go (don't leave for end)
□ Verify SKU uniqueness against existing data
□ Check folder structure after every product
□ Create checksum file (MD5 or SHA256) for verification
```

**Before Submitting:**
```
□ Run validation script: python validate_metadata.py
□ Verify all images exist
□ Verify all SKUs are unique
□ Verify primary images (one per SKU)
□ Check for typos in category_slug and subcategory_slug
□ Confirm all prices are numeric (no currency symbol)
□ Test CSV can be read (open in Excel, check encoding is UTF-8)
□ Compress entire folder with folder-name_DATE.zip
□ Calculate and store MD5 checksum of ZIP file
□ Send checksum along with data (for integrity verification)
```

### For Backend Engineers (Ingestion)

```
□ Create GCS bucket: ai-shopping-product-media
□ Enable versioning and lifecycle policies
□ Create service account with Storage Object Creator role
□ Download service account key
□ Run ingestion script (provided below)
□ Verify all products inserted in Cloud SQL
□ Verify all images uploaded to GCS
□ Run QA SQL queries (see Part 5)
□ Test API endpoints
□ Document any errors in INGESTION_ERRORS.txt
□ If errors: fix CSV, delete bad data, re-run with --force flag
```

---

## Part 8: Real-World Ecommerce Best Practices

### Image Variants (Why We Generate Multiple Sizes)

| Variant | Size | Use Case | Format | Quality |
|---------|------|----------|--------|---------|
| **Original** | 2048x2048+ | Zoom view, print | JPG | 90% quality |
| **Large** | 800x800 | Product detail page | WebP | 85% quality |
| **Card** | 400x400 | Grid listing, search results | WebP | 80% quality |
| **Thumbnail** | 200x200 | Cart, mini preview | WebP | 75% quality |

**Why WebP?**
- 25-35% smaller than JPG
- Faster downloads = better Core Web Vitals
- Modern browsers support it
- Keep JPG for fallback on older devices

### Naming Convention (Why It Matters)

**SKU Pattern:** `AB-CAT-NNNN`

```
CH-FUR-0001  → Chairs, Furniture, Product #1
SF-FUR-0145  → Sofas, Furniture, Product #145
TX-BED-0022  → Textiles, Bedding, Product #22
KW-KIT-0089  → Kitchenware, Kitchen, Product #89
CB-BED-0112  → Curtains/Blinds, Bedding, Product #112
LT-DEC-0067  → Lighting, Decor, Product #67
ST-STG-0034  → Storage, Storage category, Product #34
FD-ESS-0156  → Food/Beverages, Essentials, Product #156
BC-LIF-0089  → Baby/Children, Lifestyle, Product #89
OL-LIF-0042  → Outdoor/Living, Lifestyle, Product #42
```

**Advantages:**
- Human-readable (can guess category from SKU)
- Sortable (CH-001 < CH-002)
- Prevents conflicts (no duplicate SKUs)
- Works in URLs: `/products/CH-FUR-0001`

### Folder Slugs (Why Consistency Matters)

**Slug rules:**
- Lowercase only
- Replace spaces with hyphens
- No special characters
- Max 50 chars

**Examples:**
```
furniture → furniture
Sit & Relax → sit-relax
Lounge Living → lounge-living
Dream Space → dream-space
Cozy Fabrics → cozy-fabrics
Light Control → light-control
Cook & Serve → cook-serve
Smart Kitchens → smart-kitchens
```

This ensures URLs look clean: `/products/furniture/sit-relax/CH-FUR-0001/`

---

## Summary Table

| Aspect | Standard | Your Implementation |
|--------|----------|-------------------|
| Bucket | `{project}-product-media` | `ai-shopping-product-media` |
| Folder Pattern | `products/{category}/{sku}/{type}/` | `products/furniture/chairs/CH-FUR-001/original/001.jpg` |
| Image Types | original, thumbnail, card, large | Recommended above |
| Metadata | CSV with all product info | metadata.csv (see Part 3) |
| Schema | Add traceability columns | 10+ columns recommended (see Part 2) |
| Variants | 3+ sizes | WebP for card/thumbnail/large, JPG for original |
| Future Categories | Handled by slug system | Easy to add: just new top-level folder |
| Team Training | Clear SKU format + CSV template | Checklist provided in Part 7 |

---

## Next Steps

1. **Create GCS bucket** `ai-shopping-product-media`
2. **Update Cloud SQL schema** with new columns (run script in Part 6)
3. **Send CSV template** (Part 3) to data collection team
4. **Create validation script** (validate_metadata.py)
5. **Create ingestion script** (ingest_products.py)
6. **Train team** on folder structure and CSV format
7. **Start with pilot batch** (10-20 products) to test workflow
8. **Document any issues** and iterate

---

**Document Version:** 1.0  
**Last Updated:** June 18, 2026  
**Maintained By:** Backend Team
