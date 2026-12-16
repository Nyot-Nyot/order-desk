#!/usr/bin/env bash
# Start the OrderDesk WhatsApp Web bridge + optional Cloudflare Quick Tunnel
# so visitors can chat from real WhatsApp phones against the public Vercel API.
set -euo pipefail

API_BASE_URL="${API_BASE_URL:-https://orderdesk-api-tau.vercel.app/api/v1}"
PORT="${BRIDGE_PORT:-8787}"
BRIDGE_SECRET="${BRIDGE_SECRET:-}"
AUTO_CONFIGURE="${AUTO_CONFIGURE:-0}"
DEMO_EMAIL="${DEMO_EMAIL:-owner@orderdesk.demo}"
DEMO_PASSWORD="${DEMO_PASSWORD:-demo123}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
BRIDGE_DIR="${REPO_ROOT}/apps/whatsapp-bridge"

command -v node >/dev/null 2>&1 || { echo "Node.js (>= 20) is required." >&2; exit 1; }

if [[ ! -d "${BRIDGE_DIR}/node_modules" ]]; then
  echo "Installing WhatsApp bridge dependencies..."
  (cd "${BRIDGE_DIR}" && npm install --no-audit --no-fund)
fi

if [[ -z "${BRIDGE_SECRET}" ]]; then
  BRIDGE_SECRET="$(node -e "console.log(require('crypto').randomBytes(16).toString('hex'))")"
fi

API_BASE_URL="${API_BASE_URL%/}"
export BRIDGE_PORT="${PORT}"
export BRIDGE_HOST="127.0.0.1"
export BRIDGE_SECRET
export ORDERDESK_WEBHOOK_URL="${API_BASE_URL}/webhooks/whatsapp"

echo "=== OrderDesk Live WhatsApp Bridge ==="
echo "Webhook target : ${ORDERDESK_WEBHOOK_URL}"
echo "Bridge secret  : ${BRIDGE_SECRET}"

TUNNEL_LOG=""
BRIDGE_PID=""
TUNNEL_PID=""

cleanup() {
  [[ -n "${TUNNEL_PID}" ]] && kill "${TUNNEL_PID}" 2>/dev/null || true
  [[ -n "${BRIDGE_PID}" ]] && kill "${BRIDGE_PID}" 2>/dev/null || true
  [[ -n "${TUNNEL_LOG}" && -f "${TUNNEL_LOG}" ]] && rm -f "${TUNNEL_LOG}" || true
}
trap cleanup EXIT INT TERM

(cd "${BRIDGE_DIR}" && node src/index.js) &
BRIDGE_PID=$!
sleep 2

if command -v cloudflared >/dev/null 2>&1; then
  TUNNEL_LOG="$(mktemp)"
  echo "Starting Cloudflare Quick Tunnel to http://127.0.0.1:${PORT} ..."
  cloudflared tunnel --url "http://127.0.0.1:${PORT}" --no-autoupdate 2>"${TUNNEL_LOG}" &
  TUNNEL_PID=$!

  TUNNEL_URL=""
  for _ in $(seq 1 30); do
    sleep 1
    TUNNEL_URL="$(grep -Eo 'https://[a-z0-9-]+\.trycloudflare\.com' "${TUNNEL_LOG}" | head -n1 || true)"
    [[ -n "${TUNNEL_URL}" ]] && break
  done

  if [[ -n "${TUNNEL_URL}" ]]; then
    echo "Public Bridge URL : ${TUNNEL_URL}"
    if [[ "${AUTO_CONFIGURE}" == "1" ]] && command -v curl >/dev/null 2>&1; then
      TOKEN="$(curl -fsS -X POST "${API_BASE_URL}/auth/login" \
        -H "Content-Type: application/json" \
        -d "{\"email\":\"${DEMO_EMAIL}\",\"password\":\"${DEMO_PASSWORD}\"}" \
        | node -e "const d=JSON.parse(require('fs').readFileSync(0,'utf8')); console.log(d.data.access_token)")"
      curl -fsS -X PUT "${API_BASE_URL}/dashboard/whatsapp-live" \
        -H "Authorization: Bearer ${TOKEN}" \
        -H "Content-Type: application/json" \
        -d "{\"whatsapp_mode\":\"web_bridge\",\"bridge_url\":\"${TUNNEL_URL}\",\"bridge_secret\":\"${BRIDGE_SECRET}\"}" >/dev/null
      echo "Dashboard updated! Open https://orderdesk-web.vercel.app -> Simulasi Chat WA -> WhatsApp Nyata (HP) to scan QR."
    else
      echo "Paste Bridge URL & Secret into Dashboard -> Settings -> WhatsApp Langsung."
    fi
  else
    echo "Timed out waiting for Cloudflare Quick Tunnel URL." >&2
  fi
else
  echo "Bridge running locally on http://127.0.0.1:${PORT}"
  echo "Install cloudflared and run: cloudflared tunnel --url http://127.0.0.1:${PORT}"
fi

wait "${BRIDGE_PID}"
