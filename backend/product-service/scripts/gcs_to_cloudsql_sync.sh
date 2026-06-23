#!/bin/bash
# GCS to CloudSQL Sync Script
# Scans GCS bucket and inserts image paths directly into product_images table

set -e

# Configuration
GCS_BUCKET="cs-pcs-gcp-cr-10055-ecommerce-poc-assets"
CLOUDSQL_HOST="100.96.9.216"
CLOUDSQL_PORT="5432"
CLOUDSQL_USER="${CLOUDSQL_USER:-}"
CLOUDSQL_PASSWORD="${CLOUDSQL_PASSWORD:-}"
CLOUDSQL_DB="${CLOUDSQL_DB:-product_db}"

# Check required tools
if ! command -v gsutil &> /dev/null; then
    echo "❌ gsutil not found. Install Google Cloud SDK."
    exit 1
fi

if ! command -v psql &> /dev/null; then
    echo "❌ psql not found. Install PostgreSQL client."
    exit 1
fi

echo "📊 GCS to CloudSQL Sync"
echo "======================="
echo "Bucket: $GCS_BUCKET"
echo "CloudSQL: $CLOUDSQL_HOST:$CLOUDSQL_PORT/$CLOUDSQL_DB"
echo ""

# Create temp files
TEMP_SQL=$(mktemp)
TEMP_LOG=$(mktemp)

trap "rm -f $TEMP_SQL $TEMP_LOG" EXIT

echo "✓ Step 1: Scanning GCS bucket..."
gsutil ls -r "gs://$GCS_BUCKET/**" | grep -E '\.(jpg|jpeg|png|gif|webp)$' > "$TEMP_LOG" || true

IMAGE_COUNT=$(wc -l < "$TEMP_LOG")
echo "✓ Found $IMAGE_COUNT images in GCS"

echo ""
echo "✓ Step 2: Generating SQL INSERT statements..."

# Generate SQL for each image
cat > "$TEMP_SQL" << 'SQLEOF'
BEGIN;

-- Temp table to track inserts
CREATE TEMP TABLE image_sync_log (
    gcs_path TEXT,
    product_id INT,
    inserted BOOLEAN
);

SQLEOF

line_num=0
while IFS= read -r gcs_line; do
    # Parse: gs://bucket/Category/Subcategory/filename.ext
    # Extract just the path part (remove gs://bucket/)
    object_path=$(echo "$gcs_line" | sed "s|gs://$GCS_BUCKET/||" | xargs)
    
    if [ -z "$object_path" ]; then
        continue
    fi
    
    # Extract parts
    IFS='/' read -ra PARTS <<< "$object_path"
    category="${PARTS[0]}"
    subcategory="${PARTS[1]}"
    filename="${PARTS[-1]}"
    
    if [ -z "$category" ] || [ -z "$subcategory" ] || [ -z "$filename" ]; then
        continue
    fi
    
    # Extract SKU from filename (remove extension)
    sku="${filename%.*}"
    
    # Determine display order from filename (if numeric prefix)
    display_order=$(echo "$filename" | sed 's/[^0-9].*//' | head -c 2)
    if [ -z "$display_order" ]; then
        display_order="1"
    fi
    
    # Determine is_primary (first image = true)
    is_primary="false"
    if [ "$display_order" = "1" ] || [ "$filename" = "${PARTS[-1]}" ]; then
        is_primary="true"
    fi
    
    # Generate category/subcategory slugs
    category_slug=$(echo "$category" | tr ' ' '-' | tr '[:upper:]' '[:lower:]')
    subcategory_slug=$(echo "$subcategory" | tr ' ' '-' | tr '[:upper:]' '[:lower:]')
    
    # Build SQL INSERT
    cat >> "$TEMP_SQL" <<SQLINSERT
-- Insert image: $object_path
INSERT INTO product_images 
  (product_id, image_url, is_primary, display_order, storage_bucket, object_path, 
   mime_type, created_at, updated_at)
SELECT 
  p.id,
  'gs://$GCS_BUCKET/$object_path',
  '$is_primary'::boolean,
  $display_order,
  '$GCS_BUCKET',
  '$object_path',
  'image/jpeg',
  NOW(),
  NOW()
FROM products p
WHERE p.sku = '$(echo $sku | tr '[:lower:]' '[:upper:]')'
  AND NOT EXISTS (
    SELECT 1 FROM product_images pi 
    WHERE pi.product_id = p.id 
      AND pi.object_path = '$object_path'
  )
LIMIT 1;

SQLINSERT

    line_num=$((line_num + 1))
    if [ $((line_num % 50)) -eq 0 ]; then
        echo "  ✓ Generated $line_num SQL statements..."
    fi
done < "$TEMP_LOG"

cat >> "$TEMP_SQL" << 'SQLEOF'

COMMIT;
SQLEOF

echo "✓ Generated SQL for $line_num images"

echo ""
echo "✓ Step 3: Connecting to CloudSQL and executing..."

# Execute SQL
export PGPASSWORD="$CLOUDSQL_PASSWORD"
if psql -h "$CLOUDSQL_HOST" -p "$CLOUDSQL_PORT" -U "$CLOUDSQL_USER" -d "$CLOUDSQL_DB" -f "$TEMP_SQL"; then
    echo "✅ Sync completed successfully!"
else
    echo "❌ SQL execution failed. Check credentials and connectivity."
    echo "SQL file saved to: $TEMP_SQL"
    exit 1
fi

echo ""
echo "📊 Summary:"
echo "  Images processed: $IMAGE_COUNT"
echo "  CloudSQL updated: Yes"
echo ""
echo "🎉 GCS ↔ CloudSQL sync complete!"
