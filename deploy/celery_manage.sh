#!/bin/bash
# ============================================================================
# Manual control of the Celery worker + beat for cPanel hosting.
#
# Usage: ./deploy/celery_manage.sh {start|stop|restart|status}
# Run from your cPanel account via SSH.
# ============================================================================

ACTION="${1:-status}"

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

LOG_DIR="${CELERY_LOG_DIR:-$APP_DIR/logs}"
CELERY_CONCURRENCY="${CELERY_CONCURRENCY:-2}"

mkdir -p "$LOG_DIR"
cd "$APP_DIR" || exit 1
source "$VENV_DIR/bin/activate"

case "$ACTION" in
    start)
        python -m celery multi start worker -A main \
            --pidfile="$LOG_DIR/%n.pid" \
            --logfile="$LOG_DIR/celery_worker.log" \
            --concurrency="$CELERY_CONCURRENCY" --loglevel=INFO
        python -m celery multi start beat -A main \
            --pidfile="$LOG_DIR/%n.pid" \
            --logfile="$LOG_DIR/celery_beat.log" \
            --loglevel=INFO
        ;;
    stop)
        python -m celery multi stop worker beat -A main \
            --pidfile="$LOG_DIR/%n.pid"
        ;;
    restart)
        "$0" stop
        sleep 2
        "$0" start
        ;;
    status)
        python -m celery multi status worker beat -A main \
            --pidfile="$LOG_DIR/%n.pid"
        ;;
    *)
        echo "Usage: $0 {start|stop|restart|status}" >&2
        exit 2
        ;;
esac
