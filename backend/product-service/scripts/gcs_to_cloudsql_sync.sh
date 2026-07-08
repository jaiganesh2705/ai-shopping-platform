#!/usr/bin/env bash
# GCS -> CloudSQL image sync + local URL migration
#
# This script does two things in one run:
# 1) Migrates existing local image URLs in product_images to gs:// URLs.
# 2) Scans GCS and inserts missing product_images rows by SKU.

set -euo pipefail

usage() {
    cat <<'EOF'
Usage:
  GCS_BUCKET=<bucket> CLOUDSQL_HOST=<host> CLOUDSQL_USER=<user> CLOUDSQL_PASSWORD=<password> ./gcs_to_cloudsql_sync.sh

Optional env vars:
  CLOUDSQL_PORT=5432
  CLOUDSQL_DB=product_db
  LOCAL_IMAGE_PREFIX=http://localhost:8001/images/
  MIGRATE_EXISTING_LOCAL_PATHS=true
  DRY_RUN=false

Example:
  GCS_BUCKET=cs-pcs-gcp-cr-10055-ecommerce-poc-assets \
  CLOUDSQL_HOST=100.96.9.216 \
  CLOUDSQL_USER=ECOMMERCEPOC \
  CLOUDSQL_PASSWORD='***' \
  CLOUDSQL_DB=product_db \
  ./gcs_to_cloudsql_sync.sh
EOF
}

GCS_BUCKET="${GCS_BUCKET:-}"
CLOUDSQL_HOST="${CLOUDSQL_HOST:-}"
CLOUDSQL_PORT="${CLOUDSQL_PORT:-5432}"
CLOUDSQL_USER="${CLOUDSQL_USER:-}"
CLOUDSQL_PASSWORD="${CLOUDSQL_PASSWORD:-}"
CLOUDSQL_DB="${CLOUDSQL_DB:-product_db}"
LOCAL_IMAGE_PREFIX="${LOCAL_IMAGE_PREFIX:-http://localhost:8001/images/}"
MIGRATE_EXISTING_LOCAL_PATHS="${MIGRATE_EXISTING_LOCAL_PATHS:-true}"
DRY_RUN="${DRY_RUN:-false}"

if [[ -z "$GCS_BUCKET" || -z "$CLOUDSQL_HOST" || -z "$CLOUDSQL_USER" ]]; then
    echo "Missing required environment variables."
    usage
    exit 1
fi

if ! command -v gsutil >/dev/null 2>&1; then
    echo "gsutil not found. Install Google Cloud SDK."
    exit 1
fi

if ! command -v psql >/dev/null 2>&1; then
    echo "psql not found. Install PostgreSQL client."
    exit 1
fi

echo "GCS -> CloudSQL image sync"
echo "==========================="
echo "Bucket: ${GCS_BUCKET}"
echo "CloudSQL: ${CLOUDSQL_HOST}:${CLOUDSQL_PORT}/${CLOUDSQL_DB}"
echo "Local image prefix migration: ${MIGRATE_EXISTING_LOCAL_PATHS}"
echo "Dry run: ${DRY_RUN}"
echo

TEMP_SQL="$(mktemp)"
TEMP_LOG="$(mktemp)"
KEEP_SQL_ON_FAIL="true"

cleanup() {
    rm -f "$TEMP_LOG"
    if [[ "$KEEP_SQL_ON_FAIL" != "true" ]]; then
        rm -f "$TEMP_SQL"
    fi
}
trap cleanup EXIT

echo "Step 1/3: Scanning GCS bucket"
gsutil ls -r "gs://${GCS_BUCKET}/**" | grep -E '\.(jpg|jpeg|png|gif|webp)$' > "$TEMP_LOG" || true
IMAGE_COUNT="$(wc -l < "$TEMP_LOG" | tr -d '[:space:]')"
echo "Found ${IMAGE_COUNT} image objects"
echo

echo "Step 2/3: Generating SQL"
cat > "$TEMP_SQL" <<SQLEOF
BEGIN;

SQLEOF

if [[ "${MIGRATE_EXISTING_LOCAL_PATHS,,}" == "true" ]]; then
    cat >> "$TEMP_SQL" <<SQLEOF
-- Migrate existing local/non-gs URLs to gs://<bucket>/<object_path>
UPDATE product_images
SET
  object_path = CASE
      WHEN COALESCE(object_path, '') <> '' THEN object_path
      WHEN image_url LIKE '${LOCAL_IMAGE_PREFIX}%' THEN replace(image_url, '${LOCAL_IMAGE_PREFIX}', '')
      WHEN image_url LIKE '/%' THEN ltrim(image_url, '/')
      ELSE object_path
  END,
  storage_bucket = CASE
      WHEN image_url LIKE 'gs://%' THEN split_part(replace(image_url, 'gs://', ''), '/', 1)
      WHEN COALESCE(storage_bucket, '') = '' THEN '${GCS_BUCKET}'
      ELSE storage_bucket
  END,
  image_url = CASE
      WHEN image_url LIKE 'gs://%' THEN image_url
      WHEN COALESCE(object_path, '') <> '' THEN 'gs://${GCS_BUCKET}/' || object_path
      WHEN image_url LIKE '${LOCAL_IMAGE_PREFIX}%' THEN 'gs://${GCS_BUCKET}/' || replace(image_url, '${LOCAL_IMAGE_PREFIX}', '')
      WHEN image_url LIKE '/%' THEN 'gs://${GCS_BUCKET}/' || ltrim(image_url, '/')
      ELSE image_url
  END
WHERE image_url NOT LIKE 'gs://%'
   OR image_url LIKE '${LOCAL_IMAGE_PREFIX}%'
   OR image_url LIKE '/%';

SQLEOF
fi

line_num=0
while IFS= read -r gcs_line; do
    object_path="$(echo "$gcs_line" | sed "s|gs://${GCS_BUCKET}/||" | xargs)"
    if [[ -z "$object_path" ]]; then
        continue
    fi

    IFS='/' read -r -a PARTS <<< "$object_path"
    part_count="${#PARTS[@]}"
    if (( part_count < 1 )); then
        continue
    fi

    filename="${PARTS[$((part_count - 1))]}"
    if [[ -z "$filename" ]]; then
        continue
    fi

    sku="${filename%.*}"
    display_order="$(echo "$filename" | sed -E 's/^([0-9]{1,2}).*/\1/')"
    if [[ -z "$display_order" || "$display_order" == "$filename" ]]; then
        display_order="1"
    fi

    is_primary="false"
    if [[ "$display_order" == "1" ]]; then
        is_primary="true"
    fi

    cat >> "$TEMP_SQL" <<SQLINSERT
-- Insert image: $object_path
INSERT INTO product_images
  (product_id, image_url, is_primary, display_order, storage_bucket, object_path, mime_type, created_at, updated_at)
SELECT
  p.id,
  'gs://${GCS_BUCKET}/${object_path}',
  '${is_primary}'::boolean,
  ${display_order},
  '${GCS_BUCKET}',
  '${object_path}',
  'image/jpeg',
  NOW(),
  NOW()
FROM products p
WHERE p.sku = '$(echo "$sku" | tr '[:lower:]' '[:upper:]')'
  AND NOT EXISTS (
    SELECT 1 FROM product_images pi
    WHERE pi.product_id = p.id
      AND (pi.object_path = '${object_path}' OR pi.image_url = 'gs://${GCS_BUCKET}/${object_path}')
  )
LIMIT 1;

SQLINSERT

    line_num=$((line_num + 1))
    if (( line_num % 200 == 0 )); then
        echo "Generated ${line_num} INSERT statements..."
    fi
done < "$TEMP_LOG"

cat >> "$TEMP_SQL" <<'SQLEOF'
COMMIT;
SQLEOF

echo "Generated SQL for ${line_num} candidate image rows"
echo

if [[ "${DRY_RUN,,}" == "true" ]]; then
    echo "Step 3/3: Dry run enabled. SQL generated at: ${TEMP_SQL}"
    KEEP_SQL_ON_FAIL="true"
    exit 0
fi

echo "Step 3/3: Executing SQL on Cloud SQL"
export PGPASSWORD="$CLOUDSQL_PASSWORD"

if psql -h "$CLOUDSQL_HOST" -p "$CLOUDSQL_PORT" -U "$CLOUDSQL_USER" -d "$CLOUDSQL_DB" -f "$TEMP_SQL"; then
    KEEP_SQL_ON_FAIL="false"
    echo
    echo "Sync completed successfully"
    echo "Summary:"
    echo "  GCS images scanned: ${IMAGE_COUNT}"
    echo "  Insert statements generated: ${line_num}"
    echo "  Local URL migration executed: ${MIGRATE_EXISTING_LOCAL_PATHS}"
else
    KEEP_SQL_ON_FAIL="true"
    echo "SQL execution failed. Inspect generated SQL: ${TEMP_SQL}"
    exit 1
fi
