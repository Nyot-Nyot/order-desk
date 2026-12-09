#!/usr/bin/env bash
# Start the OrderDesk demo locally with one command.
#
# Usage:
#   ./scripts/demo_up.sh              # API + dashboard, offline WhatsApp mock
#   ./scripts/demo_up.sh --bridge     # use the WhatsApp Web bridge
#   ./scripts/demo_up.sh --down       # stop the demo again
set -euo pipefail

cd "$(dirname "$0")/.."

COMMAND="up"
ARGS=()
for arg in "$@"; do
  case "$arg" in
    --down) COMMAND="down" ;;
    --status) COMMAND="status" ;;
    *) ARGS+=("$arg") ;;
  esac
done

if command -v uv >/dev/null 2>&1; then
  exec uv run python -m scripts.demo "$COMMAND" ${ARGS[@]+"${ARGS[@]}"}
fi

exec python -m scripts.demo "$COMMAND" ${ARGS[@]+"${ARGS[@]}"}
