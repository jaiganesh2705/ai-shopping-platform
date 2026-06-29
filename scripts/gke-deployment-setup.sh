#!/usr/bin/env bash
# ============================================================================
# gke-deployment-setup.sh
# Automates local → GKE deployment configuration changes
#
# Usage:
#   bash scripts/gke-deployment-setup.sh \
#     --gcp-project pcs-gcp-cr-10055-prj-infy-hck \
#     --cloud-sql-ip 10.0.0.5 \
#     --gcs-bucket cs-pcs-gcp-cr-10055-ecommerce-poc-assets \
#     --product-db-name product_db \
#     --user-db-name ecommerceshopping-poc-dna \
#     --db-user ECOMMERCEPOC \
#     --db-password "SecurePassword123!" \
#     --jwt-secret "your-jwt-secret-key" \
#     --frontend-domain https://shopping-demo.example.com
#
# Outputs:
#   - Updates backend/product-service/.env
#   - Updates backend/user-service/.env
#   - Updates k8s/ecommerce-platform.yaml with ConfigMaps/Secrets
#   - Creates .env.gke.backup files for safety
#
# ============================================================================

set -euo pipefail

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

info()    { echo -e "${GREEN}[INFO]${NC}  $*"; }
warn()    { echo -e "${YELLOW}[WARN]${NC}  $*"; }
error()   { echo -e "${RED}[ERROR]${NC} $*" >&2; exit 1; }
separator() { echo "======================================================================"; }

# ============================================================================
# Parse arguments
# ============================================================================

GCP_PROJECT=""
CLOUD_SQL_IP=""
GCS_BUCKET=""
PRODUCT_DB_NAME=""
USER_DB_NAME=""
DB_USER=""
DB_PASSWORD=""
JWT_SECRET=""
FRONTEND_DOMAIN=""

while [[ $# -gt 0 ]]; do
    case $1 in
        --gcp-project)       GCP_PROJECT="$2";       shift 2 ;;
        --cloud-sql-ip)      CLOUD_SQL_IP="$2";      shift 2 ;;
        --gcs-bucket)        GCS_BUCKET="$2";        shift 2 ;;
        --product-db-name)   PRODUCT_DB_NAME="$2";   shift 2 ;;
        --user-db-name)      USER_DB_NAME="$2";      shift 2 ;;
        --db-user)           DB_USER="$2";           shift 2 ;;
        --db-password)       DB_PASSWORD="$2";       shift 2 ;;
        --jwt-secret)        JWT_SECRET="$2";        shift 2 ;;
        --frontend-domain)   FRONTEND_DOMAIN="$2";   shift 2 ;;
        *)                   error "Unknown option: $1" ;;
    esac
done

# ============================================================================
# Validate required arguments
# ============================================================================

[[ -z "$GCP_PROJECT" ]]      && error "Missing: --gcp-project"
[[ -z "$CLOUD_SQL_IP" ]]     && error "Missing: --cloud-sql-ip"
[[ -z "$GCS_BUCKET" ]]       && error "Missing: --gcs-bucket"
[[ -z "$PRODUCT_DB_NAME" ]]  && error "Missing: --product-db-name"
[[ -z "$USER_DB_NAME" ]]     && error "Missing: --user-db-name"
[[ -z "$DB_USER" ]]          && error "Missing: --db-user"
[[ -z "$DB_PASSWORD" ]]      && error "Missing: --db-password"
[[ -z "$JWT_SECRET" ]]       && error "Missing: --jwt-secret"
[[ -z "$FRONTEND_DOMAIN" ]]  && error "Missing: --frontend-domain (e.g. https://shopping.example.com)"

# ============================================================================
# Paths
# ============================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
PRODUCT_SERVICE_DIR="$PROJECT_ROOT/backend/product-service"
USER_SERVICE_DIR="$PROJECT_ROOT/backend/user-service"
K8S_MANIFEST="$PROJECT_ROOT/k8s/ecommerce-platform.yaml"

# ============================================================================
# Validate paths exist
# ============================================================================

[[ -d "$PRODUCT_SERVICE_DIR" ]] || error "product-service not found at $PRODUCT_SERVICE_DIR"
[[ -d "$USER_SERVICE_DIR" ]]   || error "user-service not found at $USER_SERVICE_DIR"
[[ -f "$K8S_MANIFEST" ]]       || error "k8s manifest not found at $K8S_MANIFEST"

# ============================================================================
# Show configuration summary
# ============================================================================

separator
info "GKE Deployment Configuration"
separator
echo "GCP Project:              $GCP_PROJECT"
echo "Cloud SQL IP:             $CLOUD_SQL_IP"
echo "GCS Bucket:               $GCS_BUCKET"
echo "Product DB:               $PRODUCT_DB_NAME"
echo "User DB:                  $USER_DB_NAME"
echo "DB User:                  $DB_USER"
echo "Frontend Domain:          $FRONTEND_DOMAIN"
separator
read -p "Proceed with configuration? (yes/no): " -r
if [[ ! $REPLY =~ ^[Yy][Ee][Ss]$ ]]; then
    error "Aborted by user"
fi

# ============================================================================
# Helper: URL encode password for CONNECTION STRING
# ============================================================================

urlencode() {
    local string="${1}"
    local strlen=${#string}
    local encoded=""
    local pos c o

    for (( pos=0 ; pos<strlen ; pos++ )); do
        c=${string:$pos:1}
        case "$c" in
            [-_.~a-zA-Z0-9] ) o="${c}" ;;
            * ) printf -v o '%%%02x' "'$c" ;;
        esac
        encoded+="${o}"
    done
    echo "${encoded}"
}

DB_PASSWORD_ENCODED=$(urlencode "$DB_PASSWORD")

# ============================================================================
# Update product-service .env
# ============================================================================

info "Updating product-service .env..."

PRODUCT_DB_URL="postgresql://${DB_USER}:${DB_PASSWORD_ENCODED}@${CLOUD_SQL_IP}:5432/${PRODUCT_DB_NAME}?sslmode=require"
PRODUCT_IMAGE_BASE_URL="https://storage.googleapis.com/${GCS_BUCKET}"
GCS_PUBLIC_BASE_URL="https://storage.googleapis.com"

# Backup existing .env
[[ -f "$PRODUCT_SERVICE_DIR/.env" ]] && cp "$PRODUCT_SERVICE_DIR/.env" "$PRODUCT_SERVICE_DIR/.env.local.backup"

cat > "$PRODUCT_SERVICE_DIR/.env" << EOF
# GKE Deployment Configuration (auto-generated by gke-deployment-setup.sh)
# Generated: $(date)

# Cloud SQL via Private Service Connection
DATABASE_URL=${PRODUCT_DB_URL}

# GCS image storage with signed URLs
PRODUCT_IMAGE_BASE_URL=${PRODUCT_IMAGE_BASE_URL}
GCS_PUBLIC_BASE_URL=${GCS_PUBLIC_BASE_URL}

# Enable signed URLs for secure image access
GCS_SIGNED_URLS_ENABLED=true
GCS_SIGNED_URL_TTL_SECONDS=1800
GCS_SIGNED_URL_CACHE_SECONDS=300

# GCP project for Workload Identity
GOOGLE_CLOUD_PROJECT=${GCP_PROJECT}

# Local image mounting disabled for GKE
# LOCAL_IMAGE_PATH is NOT set — StaticFiles mount will be skipped
EOF

info "✓ product-service .env updated"

# ============================================================================
# Update user-service .env
# ============================================================================

info "Updating user-service .env..."

USER_DB_URL="postgresql://${DB_USER}:${DB_PASSWORD_ENCODED}@${CLOUD_SQL_IP}:5432/${USER_DB_NAME}?sslmode=require"

# Backup existing .env
[[ -f "$USER_SERVICE_DIR/.env" ]] && cp "$USER_SERVICE_DIR/.env" "$USER_SERVICE_DIR/.env.local.backup"

cat > "$USER_SERVICE_DIR/.env" << EOF
# GKE Deployment Configuration (auto-generated by gke-deployment-setup.sh)
# Generated: $(date)

# Cloud SQL via Private Service Connection
DATABASE_URL=${USER_DB_URL}

# JWT secret for session tokens
JWT_SECRET_KEY=${JWT_SECRET}

# GCP project for Workload Identity
GOOGLE_CLOUD_PROJECT=${GCP_PROJECT}
EOF

info "✓ user-service .env updated"

# ============================================================================
# Update k8s manifest - Replace placeholder values in Secrets/ConfigMaps
# ============================================================================

info "Updating k8s manifest - replacing placeholder values..."

# Backup the k8s manifest
cp "$K8S_MANIFEST" "${K8S_MANIFEST}.backup"
info "✓ k8s manifest backed up to ${K8S_MANIFEST}.backup"

# ============================================================================
# Replace placeholder values using sed (simple & cross-platform)
# ============================================================================

# Temporary file for modifications
K8S_TEMP="${K8S_MANIFEST}.tmp"
cp "$K8S_MANIFEST" "$K8S_TEMP"

# Replace Cloud SQL endpoint IP
sed -i.bak "s|<PSC_ENDPOINT_IP>|${CLOUD_SQL_IP}|g" "$K8S_TEMP"
info "✓ Replaced <PSC_ENDPOINT_IP> with ${CLOUD_SQL_IP}"

# Replace DB password (URL-encoded)
sed -i.bak "s|<DB_PASSWORD_URLENCODED>|${DB_PASSWORD_ENCODED}|g" "$K8S_TEMP"
info "✓ Replaced <DB_PASSWORD_URLENCODED>"

# Replace product DB name
sed -i.bak "s|product_db|${PRODUCT_DB_NAME}|g" "$K8S_TEMP"
info "✓ Updated product database name to ${PRODUCT_DB_NAME}"

# Replace user DB URL completely
# First, capture the line with placeholder and replace entire connection string
sed -i.bak "s|postgresql://ECOMMERCEPOC:.*@.*:5432/ecommerceshopping-poc-dna.*|${USER_DB_URL}|g" "$K8S_TEMP"
info "✓ Updated user-service database connection string"

# Replace JWT secret placeholder
sed -i.bak "s|<YOUR_JWT_SECRET_KEY>|${JWT_SECRET}|g" "$K8S_TEMP"
info "✓ Replaced JWT_SECRET_KEY"

# Replace GCP project
sed -i.bak "s|<GCP_PROJECT>|${GCP_PROJECT}|g" "$K8S_TEMP"
info "✓ Updated GCP_PROJECT references"

# Clean up sed backup files
rm -f "$K8S_TEMP.bak"

# Replace original with updated version
mv "$K8S_TEMP" "$K8S_MANIFEST"

info "✅ k8s/ecommerce-platform.yaml updated successfully!"
info ""
info "Changes made:"
info "  • product-service-db secret: DATABASE_URL updated with real Cloud SQL connection"
info "  • user-service-db secret: DATABASE_URL and JWT_SECRET updated"
info "  • product-service-config: references ready to use"
info "  • All environment variables will be injected into pods via valueFrom"

# ============================================================================
# Create summary report
# ============================================================================

separator
info "Configuration Complete!"
separator

cat > "$PROJECT_ROOT/.gke-deployment-config" << EOF
# GKE Deployment Configuration Summary
# Generated: $(date)
# Script: gke-deployment-setup.sh

GCP_PROJECT=${GCP_PROJECT}
CLOUD_SQL_IP=${CLOUD_SQL_IP}
GCS_BUCKET=${GCS_BUCKET}
PRODUCT_DB_NAME=${PRODUCT_DB_NAME}
USER_DB_NAME=${USER_DB_NAME}
DB_USER=${DB_USER}
FRONTEND_DOMAIN=${FRONTEND_DOMAIN}

# Files Modified:
# 1. ${PRODUCT_SERVICE_DIR}/.env
#    - DATABASE_URL: sqlite:///... → postgresql://... (Cloud SQL)
#    - LOCAL_IMAGE_PATH: removed (not used on GKE)
#    - GCS_SIGNED_URLS_ENABLED: true
#
# 2. ${USER_SERVICE_DIR}/.env
#    - DATABASE_URL: sqlite:///... → postgresql://... (Cloud SQL)
#    - JWT_SECRET_KEY: set
#
# 3. ${K8S_MANIFEST}
#    - product-service-db Secret: DATABASE_URL replaced with Cloud SQL URL
#    - user-service-db Secret: DATABASE_URL and JWT_SECRET replaced
#    - All placeholders: <PSC_ENDPOINT_IP>, <DB_PASSWORD>, <JWT_SECRET> replaced

# Backups Created:
# - ${PRODUCT_SERVICE_DIR}/.env.local.backup (original local config)
# - ${USER_SERVICE_DIR}/.env.local.backup (original local config)
# - ${K8S_MANIFEST}.backup (original k8s manifest)

EOF

info "✓ Configuration summary saved to .gke-deployment-config"

# ============================================================================
# Next steps
# ============================================================================

separator
info "Next Steps:"
separator
echo ""
echo "1. VERIFY the changes:"
echo "   cat $K8S_MANIFEST | grep -A 3 'product-service-db'"
echo ""
echo "2. BUILD Docker images (uses updated .env files):"
echo "   cd $PRODUCT_SERVICE_DIR"
echo "   docker build -t gcr.io/${GCP_PROJECT}/product-service:latest ."
echo ""
echo "   cd $USER_SERVICE_DIR"
echo "   docker build -t gcr.io/${GCP_PROJECT}/user-service:latest ."
echo ""
echo "   cd $PROJECT_ROOT/frontend"
echo "   docker build -t gcr.io/${GCP_PROJECT}/frontend:latest ."
echo ""
echo "3. PUSH images to GCR:"
echo "   docker push gcr.io/${GCP_PROJECT}/product-service:latest"
echo "   docker push gcr.io/${GCP_PROJECT}/user-service:latest"
echo "   docker push gcr.io/${GCP_PROJECT}/frontend:latest"
echo ""
echo "4. DEPLOY to GKE (ConfigMaps/Secrets already updated):"
echo "   kubectl apply -f $K8S_MANIFEST"
echo ""
echo "5. VERIFY deployment:"
echo "   kubectl get configmaps,secrets,deployments,pods,svc"
echo "   kubectl logs -f deploy/product-app"
echo "   kubectl logs -f deploy/user-app"
echo ""
separator
