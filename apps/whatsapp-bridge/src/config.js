/**
 * Configuration for the OrderDesk WhatsApp Web bridge.
 *
 * Every value can be overridden through environment variables so the bridge can
 * run unchanged on a laptop (docker compose) or on a free-tier VPS.
 */
export const config = {
  /** TCP port the bridge HTTP API listens on. */
  port: Number(process.env.BRIDGE_PORT || 8787),
  /** Bind address. */
  host: process.env.BRIDGE_HOST || '0.0.0.0',
  /** Shared secret used to sign forwarded webhook payloads (HMAC-SHA256). */
  secret: process.env.BRIDGE_SECRET || '',
  /** OrderDesk webhook endpoint that receives Meta-shaped inbound payloads. */
  orderdeskWebhookUrl:
    process.env.ORDERDESK_WEBHOOK_URL || 'http://localhost:8000/api/v1/webhooks/whatsapp',
  /** Directory holding the linked-device credentials (persisted across restarts). */
  sessionDir: process.env.BRIDGE_SESSION_DIR || './session',
  /** Logical phone-number id used inside forwarded payloads. */
  phoneNumberId: process.env.BRIDGE_PHONE_NUMBER_ID || 'bridge-phone',
  /** Log verbosity. */
  logLevel: process.env.BRIDGE_LOG_LEVEL || 'info',
};
