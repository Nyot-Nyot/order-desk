/**
 * WhatsApp Web client used by the bridge.
 *
 * The bridge links a real phone number through WhatsApp Web (QR pairing) and
 * exposes it to OrderDesk as a WhatsApp transport. It is intended for
 * demonstrations only: it is not an official Meta integration.
 */
import fs from 'node:fs';
import path from 'node:path';

import makeWASocket, {
  DisconnectReason,
  downloadMediaMessage,
  useMultiFileAuthState,
} from '@whiskeysockets/baileys';
import QRCode from 'qrcode';

import { config } from './config.js';
import {
  phoneNumberFromMessageKey,
  resolveSendJid,
  signPayload,
  toMetaPayload,
} from './payload.js';

export { signPayload, toMetaPayload };

/**
 * Last exact JID (often `@lid`) each phone number messaged us from.
 * Replies must go to that JID: constructing `<number>@s.whatsapp.net`
 * fails in Baileys 7 for LID-addressed users.
 */
const jidByPhone = new Map();

/** In-memory media store for inbound attachments (voice notes, images). */
const mediaStore = new Map();

/** Latest connection state exposed through the HTTP API. */
export const state = {
  connected: false,
  phone: null,
  qr: null,
  qrDataUrl: null,
  lastError: null,
};

/**
 * Forward a Meta shaped payload to the OrderDesk webhook endpoint.
 *
 * @param {object} payload Meta shaped webhook payload
 * @returns {Promise<boolean>} whether the delivery was accepted
 */
export async function forwardToOrderDesk(payload) {
  const body = JSON.stringify(payload);
  const headers = {
    'Content-Type': 'application/json',
    'X-Hub-Signature-256': signPayload(body, config.secret),
    'X-Bridge-Source': 'whatsapp-web',
  };
  try {
    const response = await fetch(config.orderdeskWebhookUrl, {
      method: 'POST',
      headers,
      body,
    });
    if (!response.ok) {
      state.lastError = `OrderDesk webhook responded with HTTP ${response.status}`;
      return false;
    }
    state.lastError = null;
    return true;
  } catch (error) {
    state.lastError = `Unable to reach OrderDesk webhook: ${error.message}`;
    return false;
  }
}

/**
 * Boot the WhatsApp Web session and wire inbound events to OrderDesk.
 *
 * @param {object} handlers callbacks used by the HTTP API
 * @returns {Promise<object>} the Baileys socket
 */
export async function startClient(handlers) {
  fs.mkdirSync(config.sessionDir, { recursive: true });
  const { state: authState, saveCreds } = await useMultiFileAuthState(config.sessionDir);

  const socket = makeWASocket({
    auth: authState,
    printQRInTerminal: false,
    browser: ['OrderDeskBridge', 'Chrome', '120.0.0'],
    connectTimeoutMs: 60_000,
    keepAliveIntervalMs: 25_000,
    syncFullHistory: false,
  });

  socket.ev.on('creds.update', saveCreds);

  socket.ev.on('connection.update', async (update) => {
    const { connection, lastDisconnect, qr } = update;
    if (qr) {
      state.qr = qr;
      state.qrDataUrl = await QRCode.toDataURL(qr);
      handlers.onQr?.(qr, state.qrDataUrl);
    }
    if (connection === 'open') {
      state.connected = true;
      state.qr = null;
      state.qrDataUrl = null;
      state.lastError = null;
      state.phone = socket?.user?.id?.split('@')[0]?.split(':')[0] ?? null;
      handlers.onConnected?.(state.phone);
    }
    if (connection === 'close') {
      state.connected = false;
      const statusCode = lastDisconnect?.error?.output?.statusCode;
      if (statusCode !== DisconnectReason.loggedOut) {
        handlers.onDisconnected?.(lastDisconnect?.error?.message || 'connection closed');
      }
    }
  });

  socket.ev.on('messages.upsert', async ({ messages, type }) => {
    if (type && type !== 'notify') return;
    for (const message of messages) {
      try {
        const senderPhone = phoneNumberFromMessageKey(message.key);
        if (senderPhone && message.key?.remoteJid && !message.key.fromMe) {
          jidByPhone.set(senderPhone, message.key.remoteJid);
        }
        const payload = toMetaPayload(message, {
          pushName: message.pushName,
          phoneNumberId: config.phoneNumberId,
        });
        if (!payload) continue;

        const inner = message.message || {};
        const media = inner.audioMessage || inner.voiceMessage || inner.imageMessage || inner.documentMessage;
        if (media) {
          try {
            const buffer = await downloadMediaMessage(message, 'buffer');
            mediaStore.set(message.key.id, {
              buffer,
              mimeType: media.mimetype || 'application/octet-stream',
              filename: media.fileName || `${message.key.id}.bin`,
            });
          } catch (error) {
            handlers.onError?.(`media download failed: ${error.message}`);
          }
        }

        await forwardToOrderDesk(payload);
      } catch (error) {
        handlers.onError?.(`inbound message failed: ${error.message}`);
      }
    }
  });

  return socket;
}

/**
 * Return a stored inbound media attachment.
 *
 * @param {string} id media identifier
 * @returns {object|null} stored media descriptor
 */
export function getMedia(id) {
  return mediaStore.get(id) || null;
}

/**
 * Send a text message through the linked WhatsApp session.
 *
 * Tries the exact JID the recipient last messaged from first (an `@lid`
 * JID for most current users), then falls back to the constructed
 * `<number>@s.whatsapp.net` JID. Every failure is logged as a JSON
 * `send_failed` event so the presenter terminal (and the HTTP 502 body)
 * carries the real Baileys error instead of an opaque status code.
 *
 * @param {object} socket Baileys socket
 * @param {string} to recipient phone number (digits only)
 * @param {string} text message body
 * @returns {Promise<object>} send result
 */
export async function sendText(socket, to, text) {
  const digits = String(to).replace(/\D/g, '');
  const candidates = [
    ...new Set([resolveSendJid(digits, jidByPhone), `${digits}@s.whatsapp.net`]),
  ];
  let lastError = null;
  for (const jid of candidates) {
    try {
      const result = await socket.sendMessage(jid, { text: String(text) });
      return { id: result?.key?.id || null };
    } catch (error) {
      lastError = error;
      // eslint-disable-next-line no-console
      console.log(
        JSON.stringify({
          event: 'send_failed',
          jid,
          error: String(error?.message || error),
        }),
      );
    }
  }
  throw lastError || new Error('send_failed_without_error');
}

/**
 * Reset the linked session so a new phone number can be paired.
 *
 * @returns {Promise<void>} resolves when the session directory is cleared
 */
export async function resetSession() {
  const dir = path.resolve(config.sessionDir);
  if (fs.existsSync(dir)) {
    fs.rmSync(dir, { recursive: true, force: true });
  }
  fs.mkdirSync(dir, { recursive: true });
  state.connected = false;
  state.phone = null;
  state.qr = null;
  state.qrDataUrl = null;
  jidByPhone.clear();
}
