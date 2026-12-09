#!/usr/bin/env bash
# Update an existing OrderDesk deployment to the latest code.
#
# Pulls the newest revision, rebuilds the images, applies pending migrations,
# and restarts the services. Safe to run repeatedly.
set -euo pipefail

cd "$(dirname "$0")/.."

COMPOSE_PROFILES="vps,whatsapp-bridge"

log() { printf '\033[1;36m[orderdesk]\033[0m %s\n' "$*"; }
fail() { printf '\033[1;31m[orderdesk]\033[0m %s\n' "$*" >&2; exit 1; }

command -v docker >/dev/null 2>&1 || fail "Docker is not installed."
[ -f .env ] || fail "No .env file found."

log "Pulling the latest code..."
if git rev-parse --git-dir >/dev/null 2>&1; then
  git pull --ff-only || fail "git pull failed; resolve the working tree first."
else
  log "Not a git checkout — skipping git pull."
fi

log "Taking a safety backup before the update..."
./deploy/backup.sh --quiet || log "Backup skipped (continue anyway)."

log "Rebuilding images..."
docker compose --profile "$COMPOSE_PROFILES" build

log "Applying pending migrations..."
docker compose --profile "$COMPOSE_PROFILES" run --rm migrate

log "Restarting the services..."
docker compose --profile "$COMPOSE_PROFILES" up -d --remove-orphans

log "Waiting for the API to become ready..."
ready=""
for _ in $(seq 1 60); do
  if docker compose exec -T api curl -fsS http://127.0.0.1:8000/health/ready >/dev/null 2>&1; then
    ready="yes"
    break
  fi
  sleep 2
done
[ -n "$ready" ] || fail "The API did not become ready. Check 'docker compose logs api'."

log "Update complete."
docker compose ps
