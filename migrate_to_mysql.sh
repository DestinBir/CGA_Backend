#!/usr/bin/env bash
#
# migrate_to_mysql.sh
# ===================
# Complete migration script from SQLite to MySQL for CGA_Backend
#
# Usage:
#   ./migrate_to_mysql.sh                  # Interactive mode
#   ./migrate_to_mysql.sh --export-only    # Only export SQLite data
#   ./migrate_to_mysql.sh --import-only    # Only import to MySQL
#
# Prerequisites:
#   - MySQL client installed and accessible
#   - Django project in current directory
#   - .env file with DB credentials (for import phase)
#
set -euo pipefail

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FIXTURE_FILE="${SCRIPT_DIR}/mysql_migration_fixture.json"
MEDIA_BACKUP="${SCRIPT_DIR}/media_backup.tar.gz"
LOG_FILE="${SCRIPT_DIR}/migration_$(date +%Y%m%d_%H%M%S).log"

# Logging
log() {
    local level=$1
    shift
    local msg="$*"
    local timestamp
    timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    echo -e "${timestamp} [${level}] ${msg}" | tee -a "$LOG_FILE"
}

info()  { log "${GREEN}INFO${NC}" "$*"; }
warn()  { log "${YELLOW}WARN${NC}" "$*"; }
error() { log "${RED}ERROR${NC}" "$*"; }
step()  { log "${BLUE}STEP${NC}" "$*"; }

# ============================================
# PHASE 1: Export from SQLite
# ============================================
export_from_sqlite() {
    step "Phase 1: Exporting data from SQLite..."
    echo ""

    # Verify SQLite database exists
    if [ ! -f "${SCRIPT_DIR}/db.sqlite3" ]; then
        error "db.sqlite3 not found in ${SCRIPT_DIR}"
        exit 1
    fi

    local db_size
    db_size=$(du -h "${SCRIPT_DIR}/db.sqlite3" | cut -f1)
    info "SQLite database size: ${db_size}"

    # Run the export command
    info "Running Django export command..."
    cd "$SCRIPT_DIR"
    python manage.py export_for_mysql --output "$FIXTURE_FILE" 2>&1 | tee -a "$LOG_FILE"

    if [ ! -f "$FIXTURE_FILE" ]; then
        error "Export failed - fixture file not created"
        exit 1
    fi

    local fixture_size
    fixture_size=$(du -h "$FIXTURE_FILE" | cut -f1)
    local record_count
    record_count=$(python -c "import json; data=json.load(open('$FIXTURE_FILE')); print(len(data))")

    info "Export complete:"
    info "  - Fixture file: ${FIXTURE_FILE}"
    info "  - File size: ${fixture_size}"
    info "  - Total records: ${record_count}"
    echo ""
}

# ============================================
# PHASE 2: Export media files
# ============================================
export_media() {
    step "Phase 2: Backing up media files..."
    echo ""

    if [ ! -d "${SCRIPT_DIR}/media" ]; then
        warn "No media/ directory found - skipping media backup"
        return 0
    fi

    local media_size
    media_size=$(du -sh "${SCRIPT_DIR}/media" | cut -f1)
    info "Media directory size: ${media_size}"

    info "Creating media backup archive..."
    tar -czf "$MEDIA_BACKUP" -C "${SCRIPT_DIR}" media/ 2>> "$LOG_FILE"

    if [ -f "$MEDIA_BACKUP" ]; then
        local backup_size
        backup_size=$(du -h "$MEDIA_BACKUP" | cut -f1)
        info "Media backup created: ${MEDIA_BACKUP} (${backup_size})"
    else
        error "Failed to create media backup"
    fi
    echo ""
}

# ============================================
# PHASE 3: Import to MySQL
# ============================================
import_to_mysql() {
    step "Phase 3: Importing data to MySQL..."
    echo ""

    # Source environment variables
    if [ -f "${SCRIPT_DIR}/.env" ]; then
        set -a
        source "${SCRIPT_DIR}/.env"
        set +a
    else
        error ".env file not found. Create it with DB_NAME, DB_USER, DB_PASSWORD"
        error "See .env.example for reference."
        exit 1
    fi

    # Verify MySQL credentials
    if [ -z "${DB_NAME:-}" ] || [ -z "${DB_USER:-}" ] || [ -z "${DB_PASSWORD:-}" ]; then
        error "MySQL credentials not set in .env"
        error "Required: DB_NAME, DB_USER, DB_PASSWORD"
        exit 1
    fi

    local DB_HOST="${DB_HOST:-localhost}"
    local DB_PORT="${DB_PORT:-3306}"

    info "Target MySQL database: ${DB_NAME}"
    info "MySQL host: ${DB_HOST}:${DB_PORT}"
    info "MySQL user: ${DB_USER}"
    echo ""

    # Test MySQL connection
    info "Testing MySQL connection..."
    if ! mysql -h "$DB_HOST" -P "$DB_PORT" -u "$DB_USER" -p"$DB_PASSWORD" -e "SELECT 1;" > /dev/null 2>&1; then
        error "Cannot connect to MySQL. Check your credentials."
        error "Connection details: ${DB_USER}@${DB_HOST}:${DB_PORT}"
        exit 1
    fi
    info "MySQL connection successful!"

    # Create database if it doesn't exist
    info "Ensuring database '${DB_NAME}' exists..."
    mysql -h "$DB_HOST" -P "$DB_PORT" -u "$DB_USER" -p"$DB_PASSWORD" \
        -e "CREATE DATABASE IF NOT EXISTS \`${DB_NAME}\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;" 2>> "$LOG_FILE"
    info "Database ready."

    # Run Django migrations to create tables
    info "Running Django migrations on MySQL..."
    cd "$SCRIPT_DIR"
    python manage.py migrate --database=default 2>&1 | tee -a "$LOG_FILE"

    # Verify fixture file exists
    if [ ! -f "$FIXTURE_FILE" ]; then
        error "Fixture file not found: ${FIXTURE_FILE}"
        error "Run with --export-only first, or run without flags."
        exit 1
    fi

    # Load data into MySQL
    info "Loading fixture data into MySQL..."
    info "This may take a while for large datasets..."
    echo ""

    python manage.py loaddata "$FIXTURE_FILE" 2>&1 | tee -a "$LOG_FILE"

    # Verify record counts
    info "Verifying migration..."
    python manage.py shell -c "
import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'main.settings')
import django
django.setup()
from django.apps import apps

print('\n=== MySQL Record Counts ===')
for model in apps.get_models():
    try:
        count = model._default_manager.using('default').all().count()
        if count > 0:
            print(f'  {model._meta.app_label}.{model.__name__}: {count}')
    except Exception:
        pass
" 2>&1 | tee -a "$LOG_FILE"

    echo ""
    info "MySQL import complete!"
    echo ""
}

# ============================================
# PHASE 4: Copy media files
# ============================================
copy_media_to_server() {
    step "Phase 4: Copying media files to server..."
    echo ""

    if [ ! -f "$MEDIA_BACKUP" ]; then
        warn "No media backup found - skipping media copy"
        return 0
    fi

    echo -e "${YELLOW}Media files need to be copied to your server.${NC}"
    echo ""
    echo "Options:"
    echo "  1. SCP (if server is accessible via SSH):"
    echo "     scp ${MEDIA_BACKUP} user@server:/path/to/project/"
    echo "     ssh user@server 'cd /path/to/project && tar -xzf media_backup.tar.gz'"
    echo ""
    echo "  2. cPanel File Manager:"
    echo "     - Upload ${MEDIA_BACKUP} via File Manager"
    echo "     - Extract on server"
    echo ""
    echo "  3. FTP/SFTP:"
    echo "     - Upload the entire media/ folder"
    echo ""
}

# ============================================
# MAIN
# ============================================
main() {
    echo ""
    echo -e "${BLUE}╔══════════════════════════════════════════════════════════╗${NC}"
    echo -e "${BLUE}║     CGA_Backend: SQLite → MySQL Migration Tool         ║${NC}"
    echo -e "${BLUE}╚══════════════════════════════════════════════════════════╝${NC}"
    echo ""
    info "Migration log: ${LOG_FILE}"
    echo ""

    case "${1:-}" in
        --export-only)
            export_from_sqlite
            export_media
            echo ""
            info "Export phase complete. Fixture: ${FIXTURE_FILE}"
            info "Transfer this file and media/ to your MySQL server, then run:"
            info "  ./migrate_to_mysql.sh --import-only"
            ;;
        --import-only)
            import_to_mysql
            copy_media_to_server
            ;;
        *)
            export_from_sqlite
            export_media
            echo ""
            echo -e "${YELLOW}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
            echo -e "${YELLOW}  Export complete! Now transfer files to your server:${NC}"
            echo -e "${YELLOW}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
            echo ""
            echo "  Files to transfer:"
            echo "    - ${FIXTURE_FILE}"
            echo "    - ${MEDIA_BACKUP} (if exists)"
            echo "    - .env (with MySQL credentials)"
            echo "    - manage.py, main/, all app directories"
            echo ""
            echo "  On your server, run:"
            echo "    ./migrate_to_mysql.sh --import-only"
            echo ""
            ;;
    esac

    info "Full log saved to: ${LOG_FILE}"
}

main "$@"
