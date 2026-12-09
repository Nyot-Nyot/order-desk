#!/usr/bin/env bash
# Report the health of the running OrderDesk stack.
#
# Exit code 0 = everything healthy, 1 = at least one problem.
set -uo pipefail

cd "$(dirname "$0")/.."

FAILURES=0
ok() { printf '\033[1;32m  ok  \033[0m %s\n' "$*"; }
bad() { printf '\033[1;31m fail \033[0m %s\n' "$*"; FAILURES=$((FAILURES + 1)); }

printf '\033[1;36m[orderdesk] stack health\033[0m\n'

# --- containers ------------------------------------------------------------
if command -v docker >/dev/null 2>&1; then
  running=$(docker compose ps --services --filter status=running 2>/dev/null | sort | tr '\n' ' ')
  printf '  running: %s\n' "${running:-<none>}"
  for service in api worker scheduler frontend; do
    state=$(docker compose ps --format '{{.Service}} {{.State}}' "$service" 2>/dev/null | head -n 1)
    case "$state" in
      *running*) ok "$service is running" ;;
      *) bad "$service is not running" ;;
    esac
  done
else
  bad "docker is not installed"
fi

# --- API -------------------------------------------------------------------
api_url="${API_HEALTH_URL:-http://127.0.0.1:8000/health/ready}"
if command -v curl >/dev/null 2>&1; then
  if curl -fsS --max-time 10 "$api_url" >/dev/null 2>&1; then
    ok "API readiness: $api_url"
  else
    bad "API readiness check failed: $api_url"
  fi
else
  printf '  skip: curl is not installed\n'
fi

# --- frontend --------------------------------------------------------------
frontend_url="${FRONTEND_HEALTH_URL:-http://127.0.0.1:3000/}"
if command -v curl >/dev/null 2>&1; then
  if curl -fsS --max-time 10 "$frontend_url" >/dev/null 2>&1; then
    ok "Frontend: $frontend_url"
  else
    bad "Frontend check failed: $frontend_url"
  fi
fi

# --- bridge ----------------------------------------------------------------
if command -v curl >/dev/null 2>&1; then
  bridge_status=$(curl -fsS --max-time 5 http://127.0.0.1:8787/health 2>/dev/null || true)
  if [ -n "$bridge_status" ]; then
    case "$bridge_status" in
      *'"connected":true'*) ok "WhatsApp bridge is paired" ;;
      *) printf '  note: WhatsApp bridge is running but not paired yet\n' ;;
    esac
  fi
fi

printf '\n'
if [ "$FAILURES" -gt 0 ]; then
  printf '\033[1;31m[orderdesk] %s problem(s) detected\033[0m\n' "$FAILURES"
  exit 1
fi
printf '\033[1;32m[orderdesk] everything looks healthy\033[0m\n'
