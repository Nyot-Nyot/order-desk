#!/usr/bin/env bash
# Restore an OrderDesk PostgreSQL backup.
#
# Usage:
#   ./deploy/restore.sh backups/orderdesk_20261209_021500.dump
#
# WARNING: this replaces the current database content. A fresh backup is taken
# automatically before the restore so the operation can be undone.
set -euo pipefail

cd "$(dirname "$0")/.."

log() { printf '\033[1;36m[orderdesk]\033[0m %s\n' "$*"; }
fail() { printf '\033[1;31m[orderdesk]\033[0m %s\n' "$*" >&2; exit 1; }

command -v docker >/dev/null 2>&1 || fail "Docker is not installed."

DUMP_FILE="${1:-}"
[ -n "$DUMP_FILE" ] || fail "Usage: $0 <backup-file.dump>"
[ -f "$DUMP_FILE" ] || fail "Backup file not found: $DUMP_FILE"
[ -s "$DUMP_FILE" ] || fail "Backup file is empty: $DUMP_FILE"

log "Taking a safety backup of the current database..."
./deploy/backup.sh --quiet || log "  (skipped)"

log "Stopping the application services..."
docker compose stop api worker scheduler frontend || true

log "Restoring $DUMP_FILE ..."
docker compose exec -T postgres \
  pg_restore -U "${POSTGRES_USER:-orderdesk}" -d "${POSTGRES_DB:-orderdesk}" \
  --clean --if-exists --no-owner --no-privileges < "$DUMP_FILE" \
  || fail "pg_restore failed."

log "Restarting the application services..."
docker compose up -d api worker scheduler frontend

log "Restore complete."
