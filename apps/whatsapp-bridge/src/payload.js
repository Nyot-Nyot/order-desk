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
/**
 * Extract the phone-number digits for an inbound message key, resolving
 * WhatsApp's newer `@lid` addressing through `remoteJidAlt`/`senderPn`.
 * Returns null for group, broadcast, channel, and malformed JIDs.
 */
export function phoneNumberFromMessageKey(key) {
  if (!key) return null;
  const rawJid = key.remoteJid || '';
  if (
    !rawJid
    || rawJid.endsWith('@g.us')
    || rawJid.endsWith('@broadcast')
    || rawJid.endsWith('@newsletter')
  ) {
    return null;
  }
  const effectiveJid =
    rawJid.endsWith('@lid') && (key.remoteJidAlt || key.senderPn)
      ? String(key.remoteJidAlt || key.senderPn)
      : rawJid;
  const digits = effectiveJid.split('@')[0].split(':')[0].replace(/\D/g, '');
  return digits || null;
}

/**
 * Resolve the JID to send to for a phone number.
 *
 * Baileys 7 / current WhatsApp address many users by `@lid` JIDs only.
 * Replying to a constructed `<numbers>@s.whatsapp.net` JID can then fail
 * inside Baileys ("No LID for user" during Signal session setup), so the
 * exact JID the peer last messaged from wins when we have seen one.
 */
export function resolveSendJid(to, jidByPhone) {
  const digits = String(to || '').replace(/\D/g, '');
  const mapped = jidByPhone?.get?.(digits);
  return mapped || `${digits}@s.whatsapp.net`;
}

export function toMetaPayload(message, context = {}) {
  if (!message || !message.key) return null;
  if (message.key.fromMe) return null; // ignore outbound echoes sent by the paired phone

  const sender = phoneNumberFromMessageKey(message.key);
  if (!sender) {
    return null; // ignore group chats, broadcasts, and channels
  }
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
