/**
 * Unit tests for the WhatsApp Web bridge payload translation helpers.
 *
 * Run with: npm test
 */
import assert from 'node:assert/strict';
import { test } from 'node:test';

import {
  phoneNumberFromMessageKey,
  resolveSendJid,
  signPayload,
  toMetaPayload,
} from '../src/payload.js';

test('text messages become Meta Cloud API shaped payloads', () => {
  const payload = toMetaPayload(
    {
      key: { remoteJid: '628123456789@s.whatsapp.net', id: 'wamid.BRIDGE.1' },
      message: { conversation: 'Halo Pak Budi' },
      messageTimestamp: 1700000000,
    },
    { pushName: 'Pak Budi', phoneNumberId: 'bridge-phone' },
  );

  assert.ok(payload);
  assert.equal(payload.object, 'whatsapp_business_account');
  const entry = payload.entry[0];
  assert.equal(entry.id, 'bridge-phone');
  const change = entry.changes[0];
  assert.equal(change.field, 'messages');
  const message = change.value.messages[0];
  assert.equal(message.from, '628123456789');
  assert.equal(message.id, 'wamid.BRIDGE.1');
  assert.equal(message.type, 'text');
  assert.equal(message.text.body, 'Halo Pak Budi');
  assert.equal(change.value.contacts[0].wa_id, '628123456789');
  assert.equal(change.value.contacts[0].profile.name, 'Pak Budi');
});

test('group chats, broadcasts, channels, and self echoes are ignored', () => {
  assert.equal(
    toMetaPayload({ key: { remoteJid: '6281@g.us', id: 'x' }, message: { conversation: 'hi' } }),
    null,
  );
  assert.equal(
    toMetaPayload({ key: { remoteJid: '6281@broadcast', id: 'x' }, message: { conversation: 'hi' } }),
    null,
  );
  assert.equal(
    toMetaPayload({
      key: { remoteJid: '6281@s.whatsapp.net', id: 'x', fromMe: true },
      message: { conversation: 'echo' },
    }),
    null,
  );
  assert.equal(toMetaPayload(null), null);
});

test('Baileys lid JIDs fall back to remoteJidAlt phone numbers', () => {
  const payload = toMetaPayload({
    key: {
      remoteJid: '12345678901234@lid',
      remoteJidAlt: '6281234567890:12@s.whatsapp.net',
      id: 'wamid.LID.1',
    },
    message: { conversation: 'pesan beras 2 karung' },
  });
  assert.ok(payload);
  assert.equal(payload.entry[0].changes[0].value.messages[0].from, '6281234567890');
});

test('phone numbers resolve from lid and pn JIDs, groups excluded', () => {
  assert.equal(
    phoneNumberFromMessageKey({
      remoteJid: '12345678901234@lid',
      remoteJidAlt: '6281234567890:12@s.whatsapp.net',
    }),
    '6281234567890',
  );
  assert.equal(
    phoneNumberFromMessageKey({ remoteJid: '6281234567890@s.whatsapp.net' }),
    '6281234567890',
  );
  assert.equal(phoneNumberFromMessageKey({ remoteJid: '6281@g.us' }), null);
  assert.equal(phoneNumberFromMessageKey({}), null);
  assert.equal(phoneNumberFromMessageKey(null), null);
});

test('replies prefer the exact lid JID the peer messaged from', () => {
  const jidByPhone = new Map([['6281234567890', '12345678901234@lid']]);
  assert.equal(resolveSendJid('+6281234567890', jidByPhone), '12345678901234@lid');
  assert.equal(
    resolveSendJid('628999888777', jidByPhone),
    '628999888777@s.whatsapp.net',
  );
  assert.equal(
    resolveSendJid('+628111222333', new Map()),
    '628111222333@s.whatsapp.net',
  );
});

test('voice notes are forwarded as audio messages', () => {
  const payload = toMetaPayload({
    key: { remoteJid: '628123456789@s.whatsapp.net', id: 'wamid.AUDIO.1' },
    message: { audioMessage: { mimetype: 'audio/ogg; codecs=opus' } },
  });
  assert.ok(payload);
  const message = payload.entry[0].changes[0].value.messages[0];
  assert.equal(message.type, 'audio');
  assert.equal(message.audio.mime_type, 'audio/ogg; codecs=opus');
});

test('documents keep their filename', () => {
  const payload = toMetaPayload({
    key: { remoteJid: '628123456789@s.whatsapp.net', id: 'wamid.DOC.1' },
    message: { documentMessage: { mimetype: 'application/pdf', fileName: 'invoice.pdf' } },
  });
  assert.ok(payload);
  const message = payload.entry[0].changes[0].value.messages[0];
  assert.equal(message.type, 'document');
  assert.equal(message.document.filename, 'invoice.pdf');
});

test('unsupported message types do not break the pipeline', () => {
  const payload = toMetaPayload({
    key: { remoteJid: '628123456789@s.whatsapp.net', id: 'wamid.STICKER.1' },
    message: { stickerMessage: {} },
  });
  assert.ok(payload);
  const message = payload.entry[0].changes[0].value.messages[0];
  assert.equal(message.type, 'unsupported');
});

test('the webhook signature matches the Meta HMAC-SHA256 format', () => {
  const signature = signPayload('{"a":1}', 'secret');
  assert.match(signature, /^sha256=[0-9a-f]{64}$/);
  assert.equal(signature, signPayload('{"a":1}', 'secret'));
  assert.notEqual(signature, signPayload('{"a":2}', 'secret'));
});
