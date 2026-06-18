# Quick Start: Product Ingestion Pipeline
## For Backend Engineers

---

## 1. Setup (First Time Only)

### 1.1 Prerequisites
```bash
# Install Python 3.10+
python --version  # should be >= 3.10

# Install dependencies
cd backend/product-service
pip install -r requirements.txt
pip install google-cloud-storage pillow pandas sqlalchemy psycopg2-binary python-dotenv
```

### 1.2 GCS Bucket Setup
```bash
# Create bucket (if not exists)
gsutil mb -l us-central1 gs://ai-shopping-product-media

# Enable versioning
gsutil versioning set on gs://ai-shopping-product-media

# Set lifecycle policy (delete raw/ after 90 days)
cat > lifecycle.json << EOF
{
  "lifecycle": {
    "rule": [
      {
        "action": {"type": "Delete"},
        "condition": {"age": 90, "matchesPrefix": ["products/raw/"]}
      }
    ]
  }
}
EOF

gsutil lifecycle set lifecycle.json gs://ai-shopping-product-media

# Verify
gsutil ls -b gs://ai-shopping-product-media
```

### 1.3 Service Account Setup
```bash
# Create service account
gcloud iam service-accounts create product-ingestion \
  --display-name="Product Image Ingestion"

# Grant GCS permissions
gcloud projects add-iam-policy-binding PROJECT_ID \
  --member="serviceAccount:product-ingestion@PROJECT_ID.iam.gserviceaccount.com" \
  --role="roles/storage.objectAdmin"

# Create and download key
gcloud iam service-accounts keys create key.json \
  --iam-account=product-ingestion@PROJECT_ID.iam.gserviceaccount.com

# Set environment variable
export GOOGLE_APPLICATION_CREDENTIALS="$(pwd)/key.json"
```

### 1.4 Environment Variables
```bash
# Create .env file
cat > backend/product-service/.env << EOF
# Database
DATABASE_URL=postgresql://ECOMMERCEPOC:password@psc-host:5432/product_db?sslmode=require

# GCS
GOOGLE_APPLICATION_CREDENTIALS=/path/to/key.json

# Ingestion
GCS_BUCKET=ai-shopping-product-media
EOF
```

### 1.5 Database Migration
```bash
# Apply schema updates
cd backend/product-service
alembic upgrade head

# Verify
psql -d product_db -c "SELECT * FROM alembic_version;"
# Should show: 20260618_0002
```

---

## 2. Team Prepares Data

**Data collection team:**
1. Download CSV template: `backend/product-service/scripts/product_metadata_template.csv`
2. Create local folder structure: `raw/furniture/chairs/CH-FUR-001/` etc.
3. Place images (JPG, 2MB each, 2048x2048+ recommended)
4. Fill CSV with all required fields
5. Run validation: `python validate_metadata.py`
6. Compress and send: `zip -r product_data_2026-06-18.zip raw/ metadata.csv`

---

## 3. Ingestion (Backend Engineer)

### 3.1 Extract Data
```bash
# Receive compressed data from team
unzip product_data_2026-06-18.zip -d /tmp/product_data_2026-06-18/

# Verify structure
tree /tmp/product_data_2026-06-18/
```

### 3.2 Run Ingestion Script
```bash
cd backend/product-service

python scripts/ingest_products.py \
  --metadata-csv /tmp/product_data_2026-06-18/metadata.csv \
  --images-dir /tmp/product_data_2026-06-18/raw/ \
  --gcs-bucket ai-shopping-product-media \
  --batch-id 2026-06-18 \
  --uploaded-by "DataTeam1"
```

**Expected Output:**
```
2026-06-18 10:30:45 [INFO] ✓ CSV validation passed (28 rows)
2026-06-18 10:30:46 [INFO] 📦 Starting ingestion of 28 rows...
2026-06-18 10:30:47 [INFO] ✓ Uploaded original: products/furniture/chairs/CH-FUR-0001/original/001.jpg
2026-06-18 10:30:48 [INFO]   ✓ Generated thumbnail: ...
2026-06-18 10:30:48 [INFO]   ✓ Generated card: ...
2026-06-18 10:30:48 [INFO]   ✓ Generated large: ...
2026-06-18 10:30:48 [INFO] ✓ Row 2: CH-FUR-0001 - Nordic Dining Chair
...
============================================================
📊 INGESTION REPORT
============================================================
Categories Created: 15
Products Created: 20
Images Uploaded: 28
Attributes Created: 45
Skipped Rows: 0
Errors: 0
============================================================
```

### 3.3 Verify Ingestion
```bash
# SQL verification queries

# Check product counts
psql -d product_db << EOF
SELECT c.name, COUNT(p.id) as product_count
FROM products p
JOIN categories c ON p.category_id = c.id
WHERE p.created_at >= CURRENT_DATE
GROUP BY c.id, c.name
ORDER BY product_count DESC;
EOF

# Check for images
psql -d product_db << EOF
SELECT COUNT(*) as total_images, COUNT(DISTINCT product_id) as products_with_images
FROM product_images
WHERE created_at >= CURRENT_DATE;
EOF

# Verify primary images (should have no duplicates)
psql -d product_db << EOF
SELECT p.sku, COUNT(*) as primary_count
FROM products p
JOIN product_images pi ON p.id = pi.product_id
WHERE pi.is_primary = true AND p.created_at >= CURRENT_DATE
GROUP BY p.id, p.sku
HAVING COUNT(*) != 1;
EOF

# List GCS objects
gsutil ls -r gs://ai-shopping-product-media/products/ | head -30
```

### 3.4 API Testing
```bash
# Start backend (if not running)
cd backend/product-service
python -m uvicorn app.main:app --reload

# Test product endpoint
curl http://localhost:8000/api/v1/products/CH-FUR-0001

# Expected response:
{
  "id": 101,
  "sku": "CH-FUR-0001",
  "title": "Nordic Dining Chair",
  "price": 12500,
  "stock_qty": 20,
  "rating": 0.0,
  "images": [
    {
      "id": 201,
      "image_url": "https://storage.googleapis.com/ai-shopping-product-media/products/furniture/chairs/CH-FUR-0001/card/001.webp",
      "is_primary": true,
      "display_order": 1
    }
  ],
  "attributes": [
    {"key": "color", "value": "White"},
    {"key": "material", "value": "Wood"}
  ]
}
```

---

## 4. Troubleshooting

### Issue: "Image not found"
```bash
# Check file paths are relative to current directory
cd /tmp/product_data_2026-06-18/
python /path/to/ingest_products.py ...
```

### Issue: "Duplicate SKU"
```bash
# Check existing products
psql -d product_db -c "SELECT sku FROM products WHERE sku = 'CH-FUR-0001';"

# Either delete or use different SKU in CSV
```

### Issue: "GCS authentication failed"
```bash
# Verify credentials
echo $GOOGLE_APPLICATION_CREDENTIALS
cat $GOOGLE_APPLICATION_CREDENTIALS | head

# Re-authenticate if needed
gcloud auth activate-service-account --key-file=key.json
```

### Issue: "Database connection failed"
```bash
# Test connection
psql postgresql://user:password@host:5432/product_db -c "SELECT 1;"

# Check .env file
cat .env | grep DATABASE_URL
```

---

## 5. Repeat for Next Batch

**Day 2 (next batch of images):**
```bash
# Team prepares data again
# Team sends: product_data_2026-06-19.zip

# Backend runs ingestion
python scripts/ingest_products.py \
  --metadata-csv /tmp/product_data_2026-06-19/metadata.csv \
  --images-dir /tmp/product_data_2026-06-19/raw/ \
  --batch-id 2026-06-19 \
  --uploaded-by "DataTeam1"

# Verify
psql -d product_db -c "
  SELECT COUNT(*) FROM products WHERE created_at >= CURRENT_DATE;
"
```

---

## 6. Monitoring

### Storage Usage
```bash
# Check GCS bucket size
gsutil du -sh gs://ai-shopping-product-media/

# Check objects by type
gsutil ls -r gs://ai-shopping-product-media/products/ | \
  grep -oE '\/(original|thumbnail|card|large)\/' | \
  sort | uniq -c
```

### Database Size
```bash
# Check product_images table size
psql -d product_db -c "
  SELECT pg_size_pretty(pg_total_relation_size('product_images'));
"
```

### Ingestion Batches
```bash
# List all batches
psql -d product_db << EOF
SELECT DISTINCT ingestion_batch_id, COUNT(*) as image_count, 
       uploaded_by, MAX(created_at) as last_upload
FROM product_images
GROUP BY ingestion_batch_id, uploaded_by
ORDER BY created_at DESC;
EOF
```

---

## 7. Rollback (If Needed)

```bash
# Delete products from failed batch
psql -d product_db << EOF
DELETE FROM product_images WHERE ingestion_batch_id = '2026-06-18';
DELETE FROM product_attributes WHERE product_id IN 
  (SELECT id FROM products WHERE created_at >= '2026-06-18'::date);
DELETE FROM products WHERE created_at >= '2026-06-18'::date;
EOF

# Delete GCS objects
gsutil -m rm -r gs://ai-shopping-product-media/products/furniture/chairs/CH-FUR-0001/
```

---

## Reference

| File | Purpose |
|------|---------|
| `IMAGE_STORAGE_INGESTION_GUIDE.md` | Complete training guide (Parts 1-8) |
| `product_metadata_template.csv` | CSV template with sample data |
| `ingest_products.py` | Main ingestion script |
| `alembic/versions/20260618_0002_...py` | Database schema migration |

---

**Version:** 1.0  
**Updated:** June 18, 2026
