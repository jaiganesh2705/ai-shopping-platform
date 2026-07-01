#!/usr/bin/env bash

set -euo pipefail

usage() {
  cat <<'EOF'
Usage:
  bash scripts/gke-cloudsql-data-load.sh \
    --cloud-sql-ip <private-ip> \
    --db-user <db-user> \
    --db-password <db-password> \
    --product-db-name <db-name> \
    --user-db-name <db-name> \
    --gcs-bucket <bucket-name> \
    [--seed-related true|false]

What it does:
  1) Runs Alembic migrations for product-service and user-service on Cloud SQL
  2) Seeds product categories/products/synonyms into product DB
  3) Optionally seeds related_products + product_attributes (default: true)
  4) Syncs product_images using GCS bucket into Cloud SQL
  5) Prints verification counts

Prerequisites:
  - python3, gsutil, psql available in PATH
  - Network connectivity to Cloud SQL private IP
EOF
}

require_cmd() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "Missing required command: $1"
    exit 1
  fi
}

CLOUD_SQL_IP=""
DB_USER=""
DB_PASSWORD=""
PRODUCT_DB_NAME=""
USER_DB_NAME=""
GCS_BUCKET=""
SEED_RELATED="true"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --cloud-sql-ip) CLOUD_SQL_IP="${2:-}"; shift 2 ;;
    --db-user) DB_USER="${2:-}"; shift 2 ;;
    --db-password) DB_PASSWORD="${2:-}"; shift 2 ;;
    --product-db-name) PRODUCT_DB_NAME="${2:-}"; shift 2 ;;
    --user-db-name) USER_DB_NAME="${2:-}"; shift 2 ;;
    --gcs-bucket) GCS_BUCKET="${2:-}"; shift 2 ;;
    --seed-related) SEED_RELATED="${2:-true}"; shift 2 ;;
    --help|-h) usage; exit 0 ;;
    *) echo "Unknown argument: $1"; usage; exit 1 ;;
  esac
done

if [[ -z "$CLOUD_SQL_IP" || -z "$DB_USER" || -z "$DB_PASSWORD" || -z "$PRODUCT_DB_NAME" || -z "$USER_DB_NAME" || -z "$GCS_BUCKET" ]]; then
  echo "Missing required arguments."
  usage
  exit 1
fi

require_cmd python3
require_cmd psql
require_cmd gsutil

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

ENCODED_DB_PASSWORD="$(RAW_DB_PASSWORD="$DB_PASSWORD" python3 - <<'PY'
import os
import urllib.parse
print(urllib.parse.quote(os.environ['RAW_DB_PASSWORD'], safe=''))
PY
)"

PRODUCT_DB_URL="postgresql://${DB_USER}:${ENCODED_DB_PASSWORD}@${CLOUD_SQL_IP}:5432/${PRODUCT_DB_NAME}?sslmode=require"
USER_DB_URL="postgresql://${DB_USER}:${ENCODED_DB_PASSWORD}@${CLOUD_SQL_IP}:5432/${USER_DB_NAME}?sslmode=require"

echo "== CloudSQL Data Load =="
echo "Cloud SQL IP : ${CLOUD_SQL_IP}"
echo "Product DB   : ${PRODUCT_DB_NAME}"
echo "User DB      : ${USER_DB_NAME}"
echo "GCS bucket   : ${GCS_BUCKET}"
echo "Seed related : ${SEED_RELATED}"

# 1) Migrations
pushd "${REPO_ROOT}/backend/product-service" >/dev/null
DATABASE_URL="$PRODUCT_DB_URL" python3 -m alembic -c alembic.ini upgrade head
popd >/dev/null

pushd "${REPO_ROOT}/backend/user-service" >/dev/null
DATABASE_URL="$USER_DB_URL" python3 -m alembic -c alembic.ini upgrade head
popd >/dev/null

# 2) Seed product data
pushd "${REPO_ROOT}/backend/product-service" >/dev/null
DATABASE_URL="$PRODUCT_DB_URL" python3 scripts/seed_categories.py
DATABASE_URL="$PRODUCT_DB_URL" python3 scripts/seed_products.py
DATABASE_URL="$PRODUCT_DB_URL" python3 scripts/seed_synonyms.py
popd >/dev/null

# 3) Optional related/attributes seed
if [[ "${SEED_RELATED,,}" == "true" ]]; then
  export PGPASSWORD="$DB_PASSWORD"
  psql -h "$CLOUD_SQL_IP" -p 5432 -U "$DB_USER" -d "$PRODUCT_DB_NAME" <<'SQL'
-- brand attribute
INSERT INTO product_attributes (product_id, attr_key, attr_value, attr_group, created_at)
SELECT p.id, 'brand', COALESCE(NULLIF(p.brand, ''), 'HomeDeco'), 'meta', NOW()
FROM products p
WHERE NOT EXISTS (
  SELECT 1
  FROM product_attributes pa
  WHERE pa.product_id = p.id
    AND pa.attr_key = 'brand'
    AND pa.attr_value = COALESCE(NULLIF(p.brand, ''), 'HomeDeco')
);

-- stock band attribute
INSERT INTO product_attributes (product_id, attr_key, attr_value, attr_group, created_at)
SELECT p.id,
       'stock_band',
       CASE
         WHEN p.stock_qty <= 10 THEN 'low'
         WHEN p.stock_qty <= 50 THEN 'medium'
         ELSE 'high'
       END,
       'inventory',
       NOW()
FROM products p
WHERE NOT EXISTS (
  SELECT 1
  FROM product_attributes pa
  WHERE pa.product_id = p.id
    AND pa.attr_key = 'stock_band'
    AND pa.attr_value = CASE
      WHEN p.stock_qty <= 10 THEN 'low'
      WHEN p.stock_qty <= 50 THEN 'medium'
      ELSE 'high'
    END
);

-- related products (top 3 in same category)
WITH ranked AS (
  SELECT p1.id AS product_id,
         p2.id AS related_product_id,
         ROW_NUMBER() OVER (
           PARTITION BY p1.id
           ORDER BY p2.is_featured DESC, p2.updated_at DESC, p2.id DESC
         ) AS rn
  FROM products p1
  JOIN products p2
    ON p1.category_id = p2.category_id
   AND p1.id <> p2.id
  WHERE p1.is_active = TRUE
    AND p2.is_active = TRUE
)
INSERT INTO related_products (
  product_id,
  related_product_id,
  relation_type,
  score,
  source,
  created_at
)
SELECT r.product_id,
       r.related_product_id,
       'similar',
       0.7500,
       'seed-script',
       NOW()
FROM ranked r
WHERE r.rn <= 3
  AND NOT EXISTS (
    SELECT 1
    FROM related_products rp
    WHERE rp.product_id = r.product_id
      AND rp.related_product_id = r.related_product_id
      AND rp.relation_type = 'similar'
  );
SQL
fi

# 4) Sync GCS image paths to Cloud SQL product_images
pushd "${REPO_ROOT}/backend/product-service/scripts" >/dev/null
GCS_BUCKET="$GCS_BUCKET" \
CLOUDSQL_HOST="$CLOUD_SQL_IP" \
CLOUDSQL_PORT="5432" \
CLOUDSQL_USER="$DB_USER" \
CLOUDSQL_PASSWORD="$DB_PASSWORD" \
CLOUDSQL_DB="$PRODUCT_DB_NAME" \
MIGRATE_EXISTING_LOCAL_PATHS="true" \
DRY_RUN="false" \
bash ./gcs_to_cloudsql_sync.sh
popd >/dev/null

# 5) Verify counts
export PGPASSWORD="$DB_PASSWORD"
psql -h "$CLOUD_SQL_IP" -p 5432 -U "$DB_USER" -d "$PRODUCT_DB_NAME" <<'SQL'
SELECT 'categories' AS table_name, COUNT(*) FROM categories
UNION ALL SELECT 'products', COUNT(*) FROM products
UNION ALL SELECT 'product_images', COUNT(*) FROM product_images
UNION ALL SELECT 'product_attributes', COUNT(*) FROM product_attributes
UNION ALL SELECT 'related_products', COUNT(*) FROM related_products
UNION ALL SELECT 'product_synonyms', COUNT(*) FROM product_synonyms
ORDER BY table_name;
SQL

psql -h "$CLOUD_SQL_IP" -p 5432 -U "$DB_USER" -d "$USER_DB_NAME" <<'SQL'
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'public'
ORDER BY table_name;
SQL

echo "CloudSQL migration + seed complete."
