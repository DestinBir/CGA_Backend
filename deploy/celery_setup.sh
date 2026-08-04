#!/bin/bash
# ============================================================================
# One-time Celery setup on cPanel: installs dependencies and creates log dirs.
#
# Run once from your cPanel account via SSH:
#   bash deploy/celery_setup.sh
# ============================================================================

set -e

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

VENV_DIR="${CELERY_VENV:-}"
if [ -z "$VENV_DIR" ] && [ -d "$APP_DIR/env" ]; then
    VENV_DIR="$APP_DIR/env"
fi
if [ -z "$VENV_DIR" ]; then
    APP_NAME="$(basename "$APP_DIR")"
    for d in "$HOME"/virtualenv/*/*/; do
        [ -x "$d/bin/python" ] || continue
        if [ "$(basename "$(dirname "$d")")" = "$APP_NAME" ]; then
            VENV_DIR="${d%/}"
            break
        fi
    done
fi
if [ -z "$VENV_DIR" ] || [ ! -x "$VENV_DIR/bin/python" ]; then
    echo "ERROR: could not find the Python virtualenv. Set CELERY_VENV in the script or env." >&2
    exit 1
fi

cd "$APP_DIR"

echo "==> Installing Python dependencies in $VENV_DIR"
source "$VENV_DIR/bin/activate"
pip install -r requirements.txt

echo "==> Creating log directory"
mkdir -p "$APP_DIR/logs"

echo "==> Done. Next steps:"
echo "    1) Make sure Redis is enabled on your account (cPanel -> Software -> Redis)."
echo "    2) Check CELERY_BROKER_URL in your .env points to Redis."
echo "    3) Start once manually:  bash deploy/celery_manage.sh start"
echo "    4) Check:                bash deploy/celery_manage.sh status"
echo "    5) Add this cron job in cPanel -> Cron Jobs:"
echo "       * * * * * $APP_DIR/deploy/celery_keepalive.sh >/dev/null 2>&1"
