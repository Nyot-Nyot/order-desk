#!/usr/bin/env bash
# Bootstrap a fresh OrderDesk deployment.
#
# Builds every image, applies the database migrations, starts the complete
# stack, and waits until the API reports itself ready.
set -euo pipefail

cd "$(dirname "$0")/.."

COMPOSE_PROFILES="vps,whatsapp-bridge"

log() { printf '\033[1;36m[orderdesk]\033[0m %s\n' "$*"; }
fail() { printf '\033[1;31m[orderdesk]\033[0m %s\n' "$*" >&2; exit 1; }

command -v docker >/dev/null 2>&1 || fail "Docker is not installed. See FREE_DEPLOYMENT.md §3.1."
docker compose version >/dev/null 2>&1 || fail "Docker Compose v2 is required."

if [ ! -f .env ]; then
  fail "No .env file found. Copy deploy/env.production.example to .env and fill it in."
fi

set -a
# shellcheck disable=SC1091
. ./.env
set +a

log "Validating configuration..."
docker compose --profile "$COMPOSE_PROFILES" run --rm --no-deps api \
  python -m scripts.preflight || fail "Configuration preflight failed. Fix the variables above."

log "Building images..."
docker compose --profile "$COMPOSE_PROFILES" build

log "Applying database migrations..."
docker compose --profile "$COMPOSE_PROFILES" run --rm migrate

log "Starting the stack..."
docker compose --profile "$COMPOSE_PROFILES" up -d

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

log "Stack is up."
docker compose ps

PUBLIC_HOSTNAME="${PUBLIC_HOSTNAME:-localhost}"
printf '\n'
printf '  Dashboard : https://%s\n' "$PUBLIC_HOSTNAME"
printf '  API health: https://%s/health/ready\n' "$PUBLIC_HOSTNAME"
printf '  Login     : owner@orderdesk.demo / demo123  (when AUTH_MODE=local_demo)\n'
printf '  Bridge QR : http://127.0.0.1:8787/qr  (when the bridge profile is enabled)\n'
printf '\n'
