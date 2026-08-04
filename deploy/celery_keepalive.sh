#!/bin/bash
# ============================================================================
# Celery keep-alive for cPanel shared hosting.
#
# Schedule this from cPanel -> Cron Jobs so worker + beat restart if they die:
#   * * * * * /home/USER/cga_website/deploy/celery_keepalive.sh >/dev/null 2>&1
#
# If Redis is not enabled yet, enable it first via cPanel -> Software -> Redis
# (or ask your host). The broker URL is read from your .env (CELERY_BROKER_URL).
# ============================================================================

# --- CONFIG -----------------------------------------------------------------
# APP_DIR is detected from this script's location.
# VENV_DIR is auto-detected in this order:
#   1. $CELERY_VENV (override)
#   2. $APP_DIR/env
#   3. cPanel "Setup Python App" layout: ~/virtualenv/<app>/<version>/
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
# -----------------------------------------------------------------------------

mkdir -p "$LOG_DIR"
cd "$APP_DIR" || exit 1
source "$VENV_DIR/bin/activate"

WORKER_PIDFILE="$LOG_DIR/worker.pid"
BEAT_PIDFILE="$LOG_DIR/beat.pid"

is_alive() {
    local pidfile="$1"
    local pattern="$2"
    if [ -f "$pidfile" ]; then
        local pid
        pid="$(cat "$pidfile" 2>/dev/null)"
        [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null && return 0
    fi
    pgrep -f "$pattern" >/dev/null 2>&1 && return 0
    return 1
}

ensure_worker() {
    if is_alive "$WORKER_PIDFILE" "celery.*worker"; then
        return 0
    fi
    echo "$(date '+%F %T') starting celery worker" >> "$LOG_DIR/celery_cron.log"
    rm -f "$WORKER_PIDFILE"
    python -m celery multi start worker -A main \
        --pidfile="$LOG_DIR/%n.pid" \
        --logfile="$LOG_DIR/celery_worker.log" \
        --concurrency="$CELERY_CONCURRENCY" \
        --loglevel=INFO >> "$LOG_DIR/celery_cron.log" 2>&1
}

ensure_beat() {
    if is_alive "$BEAT_PIDFILE" "celery.*beat"; then
        return 0
    fi
    echo "$(date '+%F %T') starting celery beat" >> "$LOG_DIR/celery_cron.log"
    rm -f "$BEAT_PIDFILE"
    python -m celery multi start beat -A main \
        --pidfile="$LOG_DIR/%n.pid" \
        --logfile="$LOG_DIR/celery_beat.log" \
        --loglevel=INFO >> "$LOG_DIR/celery_cron.log" 2>&1
}

ensure_worker
ensure_beat
