#!/usr/bin/env bash
# =============================================================================
# local-demo-setup.sh
# Local demo helper: seed SQLite database, backup, and restore.
#
# Usage:
#   bash scripts/local-demo-setup.sh seed      # Run migrations + seed data
#   bash scripts/local-demo-setup.sh backup    # Back up products.db
#   bash scripts/local-demo-setup.sh restore   # Restore products.db from backup
#   bash scripts/local-demo-setup.sh status    # Show DB and backup status
#
# Requirements: Python 3 in PATH, pip dependencies installed
# =============================================================================

set -euo pipefail

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PRODUCT_SERVICE_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
DB_FILE="$PRODUCT_SERVICE_DIR/products.db"
BACKUP_DIR="$HOME/ai-shopping-demo-backup"
BACKUP_FILE="$BACKUP_DIR/products.db"

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
info()    { echo "[INFO]  $*"; }
success() { echo "[OK]    $*"; }
error()   { echo "[ERROR] $*" >&2; exit 1; }
separator() { echo "---------------------------------------------------------------"; }

require_python() {
    command -v python >/dev/null 2>&1 || command -v python3 >/dev/null 2>&1 \
        || error "Python not found. Install Python 3 and retry."
    PYTHON=$(command -v python3 2>/dev/null || command -v python)
}

# ---------------------------------------------------------------------------
# seed: Run alembic migrations + seed categories + seed products
# ---------------------------------------------------------------------------
cmd_seed() {
    separator
    info "Starting local SQLite seed for demo..."
    separator

    require_python

    cd "$PRODUCT_SERVICE_DIR"

    # Ensure DATABASE_URL points to SQLite
    export DATABASE_URL="${DATABASE_URL:-sqlite:///./products.db}"
    export GCS_SIGNED_URLS_ENABLED="false"

    if [[ "$DATABASE_URL" != sqlite* ]]; then
        error "DATABASE_URL is set to a non-SQLite value: $DATABASE_URL\nSet it to sqlite:///./products.db for local demo."
    fi

    # Step 1: Run Alembic migrations
    info "Step 1/3 — Running Alembic migrations..."
    if $PYTHON -m alembic upgrade head; then
        success "Migrations applied."
    else
        error "Alembic migration failed. Check alembic.ini and database.py."
    fi

    # Step 2: Seed categories
    info "Step 2/3 — Seeding categories..."
    if $PYTHON scripts/seed_categories.py; then
        success "Categories seeded."
    else
        error "Category seeding failed."
    fi

    # Step 3: Seed products
    info "Step 3/3 — Seeding products..."
    if $PYTHON scripts/seed_products.py; then
        success "Products seeded."
    else
        error "Product seeding failed."
    fi

    separator
    success "Seed complete. DB file: $DB_FILE"
    separator
}

# ---------------------------------------------------------------------------
# backup: Copy products.db to ~/ai-shopping-demo-backup/
# ---------------------------------------------------------------------------
cmd_backup() {
    separator
    info "Backing up $DB_FILE..."

    if [[ ! -f "$DB_FILE" ]]; then
        error "products.db not found at $DB_FILE. Run 'seed' first."
    fi

    mkdir -p "$BACKUP_DIR"
    TIMESTAMP=$(date +%Y%m%d_%H%M%S)
    TIMESTAMPED_BACKUP="$BACKUP_DIR/products_${TIMESTAMP}.db"

    # Keep latest copy + timestamped copy
    cp "$DB_FILE" "$BACKUP_FILE"
    cp "$DB_FILE" "$TIMESTAMPED_BACKUP"

    success "Backup saved:"
    echo "  Latest  : $BACKUP_FILE"
    echo "  Snapshot: $TIMESTAMPED_BACKUP"
    separator
}

# ---------------------------------------------------------------------------
# restore: Copy backup back to product-service directory
# ---------------------------------------------------------------------------
cmd_restore() {
    separator
    info "Restoring from backup..."

    if [[ ! -f "$BACKUP_FILE" ]]; then
        error "No backup found at $BACKUP_FILE. Run 'backup' first."
    fi

    # Keep existing DB as safety copy before overwriting
    if [[ -f "$DB_FILE" ]]; then
        mv "$DB_FILE" "${DB_FILE}.pre-restore"
        info "Existing DB moved to: ${DB_FILE}.pre-restore"
    fi

    cp "$BACKUP_FILE" "$DB_FILE"
    success "Restored: $BACKUP_FILE -> $DB_FILE"
    separator
}

# ---------------------------------------------------------------------------
# status: Show current state
# ---------------------------------------------------------------------------
cmd_status() {
    separator
    echo "  DB file   : $DB_FILE"
    echo "  DB exists : $([ -f "$DB_FILE" ] && echo YES || echo NO)"
    if [[ -f "$DB_FILE" ]]; then
        echo "  DB size   : $(du -sh "$DB_FILE" | cut -f1)"
        echo "  DB modified: $(date -r "$DB_FILE" '+%Y-%m-%d %H:%M:%S')"
    fi
    echo ""
    echo "  Backup dir   : $BACKUP_DIR"
    echo "  Backup exists: $([ -f "$BACKUP_FILE" ] && echo YES || echo NO)"
    if [[ -f "$BACKUP_FILE" ]]; then
        echo "  Backup size  : $(du -sh "$BACKUP_FILE" | cut -f1)"
        echo "  Backup modified: $(date -r "$BACKUP_FILE" '+%Y-%m-%d %H:%M:%S')"
    fi
    separator
}

# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
COMMAND="${1:-help}"

case "$COMMAND" in
    seed)    cmd_seed ;;
    backup)  cmd_backup ;;
    restore) cmd_restore ;;
    status)  cmd_status ;;
    *)
        echo ""
        echo "Usage: bash scripts/local-demo-setup.sh <command>"
        echo ""
        echo "Commands:"
        echo "  seed     Run Alembic migrations + seed categories + products into SQLite"
        echo "  backup   Back up products.db to ~/ai-shopping-demo-backup/"
        echo "  restore  Restore products.db from ~/ai-shopping-demo-backup/"
        echo "  status   Show current DB and backup state"
        echo ""
        ;;
esac
