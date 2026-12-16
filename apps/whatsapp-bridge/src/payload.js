/**
 * Pure helpers translating WhatsApp Web messages into Meta Cloud API payloads.
 *
 * Keeping this module free of Baileys imports makes it directly unit-testable
 * with the Node built-in test runner.
 */
import crypto from 'node:crypto';

/**
 * Compute the Meta-compatible webhook signature for a forwarded payload.
 *
 * @param {string} body raw JSON body
 * @param {string} secret shared secret
 * @returns {string} `sha256=<hex>` signature
 */
export function signPayload(body, secret = '') {
  const digest = crypto.createHmac('sha256', secret).update(body, 'utf8').digest('hex');
  return `sha256=${digest}`;
}

/**
 * Translate a WhatsApp Web message into a Meta WhatsApp Cloud API shaped payload.
 *
 * Keeping the Meta shape means OrderDesk reuses its existing webhook parser and
 * message pipeline unchanged.
 *
 * @param {object} message Baileys message object
 * @param {object} context helpers such as the contact display name
 * @returns {object|null} Meta shaped payload, or null when the message is ignored
 */
export function toMetaPayload(message, context = {}) {
  if (!message || !message.key) return null;
  if (message.key.fromMe) return null; // ignore outbound echoes sent by the paired phone

  const rawJid = message.key.remoteJid || '';
  if (
    !rawJid
    || rawJid.endsWith('@g.us')
    || rawJid.endsWith('@broadcast')
    || rawJid.endsWith('@newsletter')
  ) {
    return null; // ignore group chats, broadcasts, and channels
  }

  const effectiveJid =
    rawJid.endsWith('@lid') && (message.key.remoteJidAlt || message.key.senderPn)
      ? String(message.key.remoteJidAlt || message.key.senderPn)
      : rawJid;
  const sender = effectiveJid.split('@')[0].split(':')[0];
  const externalId = message.key.id || crypto.randomUUID();
  const timestamp = Math.floor(
    (message.messageTimestamp?.toNumber?.() ?? message.messageTimestamp ?? Date.now() / 1000),
  );
  const contactName = context.pushName || sender;
  const phoneNumberId = context.phoneNumberId || 'bridge-phone';

  const payloadMessage = {
    from: sender,
    id: externalId,
    timestamp: String(timestamp),
  };

  const inner = message.message || {};
  if (inner.conversation || inner.extendedTextMessage?.text) {
    payloadMessage.type = 'text';
    payloadMessage.text = {
      body: String(inner.conversation || inner.extendedTextMessage?.text || ''),
    };
  } else if (inner.imageMessage) {
    payloadMessage.type = 'image';
    payloadMessage.image = {
      id: externalId,
      mime_type: inner.imageMessage.mimetype || 'image/jpeg',
    };
  } else if (inner.audioMessage || inner.voiceMessage) {
    const audio = inner.audioMessage || inner.voiceMessage;
    payloadMessage.type = 'audio';
    payloadMessage.audio = {
      id: externalId,
      mime_type: audio.mimetype || 'audio/ogg',
    };
  } else if (inner.documentMessage) {
    payloadMessage.type = 'document';
    payloadMessage.document = {
      id: externalId,
      mime_type: inner.documentMessage.mimetype || 'application/octet-stream',
    };
    if (inner.documentMessage.fileName) {
      payloadMessage.document.filename = inner.documentMessage.fileName;
    }
  } else {
    payloadMessage.type = 'unsupported';
    payloadMessage.unsupported = { raw_type: Object.keys(inner)[0] || 'unknown' };
  }

  return {
    object: 'whatsapp_business_account',
    entry: [
      {
        id: phoneNumberId,
        changes: [
          {
            field: 'messages',
            value: {
              messaging_product: 'whatsapp',
              contacts: [{ wa_id: sender, profile: { name: contactName } }],
              messages: [payloadMessage],
            },
          },
        ],
      },
    ],
  };
}
