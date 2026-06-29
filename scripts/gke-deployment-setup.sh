#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
TEMPLATE_FILE="${REPO_ROOT}/k8s/ecommerce-platform.yaml"
OUTPUT_FILE="${REPO_ROOT}/k8s/ecommerce-platform.generated.yaml"

usage() {
  cat <<'EOF'
Usage:
  bash scripts/gke-deployment-setup.sh \
    --gcp-project <project-id> \
    --cloud-sql-ip <private-ip> \
    --gcs-bucket <bucket-name> \
    --product-db-name <db-name> \
    --user-db-name <db-name> \
    --db-user <username> \
    --db-password <password> \
    --jwt-secret <jwt-secret> \
    --frontend-domain <https://domain>

Optional:
  --output <path>       Output manifest path (default: k8s/ecommerce-platform.generated.yaml)
  --apply               Run kubectl apply -f on generated file
  --help                Show this help
EOF
}

require_cmd() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "Required command not found: $1"
    exit 1
  fi
}

GCP_PROJECT=""
CLOUD_SQL_IP=""
GCS_BUCKET=""
PRODUCT_DB_NAME=""
USER_DB_NAME=""
DB_USER=""
DB_PASSWORD=""
JWT_SECRET=""
FRONTEND_DOMAIN=""
APPLY_MANIFEST="false"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --gcp-project)
      GCP_PROJECT="${2:-}"
      shift 2
      ;;
    --cloud-sql-ip)
      CLOUD_SQL_IP="${2:-}"
      shift 2
      ;;
    --gcs-bucket)
      GCS_BUCKET="${2:-}"
      shift 2
      ;;
    --product-db-name)
      PRODUCT_DB_NAME="${2:-}"
      shift 2
      ;;
    --user-db-name)
      USER_DB_NAME="${2:-}"
      shift 2
      ;;
    --db-user)
      DB_USER="${2:-}"
      shift 2
      ;;
    --db-password)
      DB_PASSWORD="${2:-}"
      shift 2
      ;;
    --jwt-secret)
      JWT_SECRET="${2:-}"
      shift 2
      ;;
    --frontend-domain)
      FRONTEND_DOMAIN="${2:-}"
      shift 2
      ;;
    --output)
      OUTPUT_FILE="${2:-}"
      shift 2
      ;;
    --apply)
      APPLY_MANIFEST="true"
      shift 1
      ;;
    --help|-h)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1"
      usage
      exit 1
      ;;
  esac
done

if [[ -z "$GCP_PROJECT" || -z "$CLOUD_SQL_IP" || -z "$GCS_BUCKET" || -z "$PRODUCT_DB_NAME" || -z "$USER_DB_NAME" || -z "$DB_USER" || -z "$DB_PASSWORD" || -z "$JWT_SECRET" || -z "$FRONTEND_DOMAIN" ]]; then
  echo "Missing required arguments."
  usage
  exit 1
fi

if [[ ! -f "$TEMPLATE_FILE" ]]; then
  echo "Template not found: $TEMPLATE_FILE"
  exit 1
fi

require_cmd python3

ENCODED_DB_PASSWORD="$(RAW_DB_PASSWORD="$DB_PASSWORD" python3 - <<'PY'
import os
import urllib.parse
print(urllib.parse.quote(os.environ['RAW_DB_PASSWORD'], safe=''))
PY
)"

PRODUCT_DB_URL="postgresql://${DB_USER}:${ENCODED_DB_PASSWORD}@${CLOUD_SQL_IP}:5432/${PRODUCT_DB_NAME}?sslmode=require"
USER_DB_URL="postgresql://${DB_USER}:${ENCODED_DB_PASSWORD}@${CLOUD_SQL_IP}:5432/${USER_DB_NAME}?sslmode=require"
PRODUCT_IMAGE_BASE_URL="https://storage.googleapis.com/${GCS_BUCKET}"

export TEMPLATE_FILE OUTPUT_FILE GCP_PROJECT PRODUCT_DB_URL USER_DB_URL JWT_SECRET PRODUCT_IMAGE_BASE_URL FRONTEND_DOMAIN

python3 - <<'PY'
import os
import re
from pathlib import Path

template_path = Path(os.environ['TEMPLATE_FILE'])
output_path = Path(os.environ['OUTPUT_FILE'])

text = template_path.read_text(encoding='utf-8')

text = re.sub(
    r'(name:\s*product-service-db[\s\S]*?stringData:\s*\n\s*database_url:\s*")([^"]+)(")',
    lambda m: m.group(1) + os.environ['PRODUCT_DB_URL'] + m.group(3),
    text,
    count=1,
)

text = re.sub(
    r'(product_image_base_url:\s*")([^"]+)(")',
    lambda m: m.group(1) + os.environ['PRODUCT_IMAGE_BASE_URL'] + m.group(3),
    text,
    count=1,
)

text = re.sub(
    r'(name:\s*user-service-db[\s\S]*?stringData:\s*\n\s*database_url:\s*")([^"]+)(")',
    lambda m: m.group(1) + os.environ['USER_DB_URL'] + m.group(3),
    text,
    count=1,
)

text = re.sub(
    r'(name:\s*user-service-db[\s\S]*?\n\s*jwt_secret:\s*")([^"]*)(")',
    lambda m: m.group(1) + os.environ['JWT_SECRET'] + m.group(3),
    text,
    count=1,
)

text = re.sub(
    r'(name:\s*GOOGLE_CLOUD_PROJECT\s*\n\s*value:\s*")([^"]+)(")',
    lambda m: m.group(1) + os.environ['GCP_PROJECT'] + m.group(3),
    text,
    count=1,
)

output_path.parent.mkdir(parents=True, exist_ok=True)
output_path.write_text(text, encoding='utf-8')

print(f"Generated manifest: {output_path}")
print(f"Frontend domain captured for ingress/DNS stage: {os.environ['FRONTEND_DOMAIN']}")
PY

MASKED_PRODUCT_DB_URL="postgresql://${DB_USER}:***@${CLOUD_SQL_IP}:5432/${PRODUCT_DB_NAME}?sslmode=require"
MASKED_USER_DB_URL="postgresql://${DB_USER}:***@${CLOUD_SQL_IP}:5432/${USER_DB_NAME}?sslmode=require"

echo "Setup summary"
echo "-------------"
echo "Output file: ${OUTPUT_FILE}"
echo "GCP project: ${GCP_PROJECT}"
echo "GCS bucket: ${GCS_BUCKET}"
echo "Product DB URL: ${MASKED_PRODUCT_DB_URL}"
echo "User DB URL: ${MASKED_USER_DB_URL}"
echo "Frontend domain: ${FRONTEND_DOMAIN}"

if [[ "$APPLY_MANIFEST" == "true" ]]; then
  require_cmd kubectl
  kubectl apply -f "$OUTPUT_FILE"
  echo "Applied manifest: $OUTPUT_FILE"
else
  echo "Manifest generated only. Add --apply to apply it to cluster."
fi
