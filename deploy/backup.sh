#!/usr/bin/env bash
# Create a timestamped PostgreSQL backup of the OrderDesk database.
#
# Usage:
#   ./deploy/backup.sh            # create a backup and prune old ones
#   ./deploy/backup.sh --quiet    # same, but only print errors
#   ./deploy/backup.sh --no-prune # keep every backup
set -euo pipefail

cd "$(dirname "$0")/.."

QUIET=0
PRUNE=1
for arg in "$@"; do
  case "$arg" in
    --quiet) QUIET=1 ;;
    --no-prune) PRUNE=0 ;;
    *) printf 'Unknown option: %s\n' "$arg" >&2; exit 2 ;;
  esac
done

log() { [ "$QUIET" -eq 1 ] || printf '\033[1;36m[orderdesk]\033[0m %s\n' "$*"; }
fail() { printf '\033[1;31m[orderdesk]\033[0m %s\n' "$*" >&2; exit 1; }

command -v docker >/dev/null 2>&1 || fail "Docker is not installed."

BACKUP_DIR="${BACKUP_DIR:-backups}"
mkdir -p "$BACKUP_DIR"

STAMP="$(date +%Y%m%d_%H%M%S)"
DUMP_FILE="$BACKUP_DIR/orderdesk_${STAMP}.dump"

log "Creating backup $DUMP_FILE ..."
docker compose exec -T postgres \
  pg_dump -U "${POSTGRES_USER:-orderdesk}" -d "${POSTGRES_DB:-orderdesk}" -Fc \
  > "$DUMP_FILE" || { rm -f "$DUMP_FILE"; fail "pg_dump failed."; }

[ -s "$DUMP_FILE" ] || { rm -f "$DUMP_FILE"; fail "The backup file is empty."; }
log "Backup created: $DUMP_FILE ($(du -h "$DUMP_FILE" | cut -f1))"

if [ "$PRUNE" -eq 1 ]; then
  KEEP_DAILY="${KEEP_DAILY:-7}"
  KEEP_WEEKLY="${KEEP_WEEKLY:-4}"
  log "Pruning old backups (keep $KEEP_DAILY daily, $KEEP_WEEKLY weekly)..."
  ls -1t "$BACKUP_DIR"/orderdesk_*.dump 2>/dev/null | tail -n "+$((KEEP_DAILY + 1))" | while read -r old; do
    log "  removing $old"
    rm -f "$old"
  done
fi

log "Done."
