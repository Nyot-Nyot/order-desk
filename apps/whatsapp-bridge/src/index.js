/**
 * HTTP API of the OrderDesk WhatsApp Web bridge.
 *
 * Endpoints:
 *   GET  /health   bridge status and linked phone number
 *   GET  /qr       pairing QR code (JSON with the raw code and a PNG data URL)
 *   GET  /qr.png   pairing QR code as a PNG image (easy to scan from a browser)
 *   GET  /pairing  a ready-made pairing page showing the QR code
 *   POST /send     send a text message to a WhatsApp number
 *   GET  /media/:id download an inbound media attachment (voice notes, images)
 *   POST /relink   clear the session so another phone number can be paired
 */
import crypto from 'node:crypto';
import express from 'express';

import { config } from './config.js';
import {
  getMedia,
  resetSession,
  sendText,
  startClient,
  state,
} from './client.js';

const app = express();
app.use(express.json({ limit: '1mb' }));

let socket = null;

function isAuthorizedRequest(request) {
  if (!config.secret) return true;
  const headerSecret = request.get('x-bridge-secret');
  const authHeader = request.get('authorization');
  const bearer = authHeader?.startsWith('Bearer ') ? authHeader.slice(7).trim() : null;
  const candidate = headerSecret || bearer || '';
  const expectedBuf = Buffer.from(config.secret, 'utf8');
  const candidateBuf = Buffer.from(candidate, 'utf8');
  if (expectedBuf.length !== candidateBuf.length) return false;
  return crypto.timingSafeEqual(expectedBuf, candidateBuf);
}

function requireBridgeSecret(request, response, next) {
  if (!isAuthorizedRequest(request)) {
    response.status(401).json({ error: 'unauthorized_bridge_request' });
    return;
  }
  next();
}

app.get('/health', (_request, response) => {
  response.json({
    status: state.connected ? 'connected' : state.qr ? 'awaiting_pairing' : 'starting',
    connected: state.connected,
    phone: state.phone,
    has_qr: Boolean(state.qr),
    last_error: state.lastError,
  });
});

app.get('/qr', requireBridgeSecret, (_request, response) => {
  if (!state.qr) {
    response.status(404).json({ error: 'no_active_qr', connected: state.connected });
    return;
  }
  response.json({ qr: state.qr, data_url: state.qrDataUrl });
});

app.get('/qr.png', requireBridgeSecret, (_request, response) => {
  if (!state.qrDataUrl) {
    response.status(404).json({ error: 'no_active_qr', connected: state.connected });
    return;
  }
  const base64 = state.qrDataUrl.replace(/^data:image\/png;base64,/, '');
  response.setHeader('Content-Type', 'image/png');
  response.setHeader('Cache-Control', 'no-store');
  response.send(Buffer.from(base64, 'base64'));
});

app.get('/pairing', (_request, response) => {
  response.type('html').send(`<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <title>OrderDesk — Pair WhatsApp</title>
    <style>
      body { font-family: system-ui, sans-serif; margin: 0; padding: 3rem 1rem;
             background: #0b1120; color: #e2e8f0; text-align: center; }
      img { width: 320px; height: 320px; background: #fff; padding: 16px; border-radius: 16px; }
      h1 { font-size: 1.5rem; }
      p { color: #94a3b8; }
      code { color: #7dd3fc; }
    </style>
  </head>
  <body>
    <h1>Pair a phone with OrderDesk</h1>
    <p>Open WhatsApp &rarr; Linked devices &rarr; Link a device, then scan this code.</p>
    ${
      state.qrDataUrl
        ? `<img src="${state.qrDataUrl}" alt="WhatsApp pairing QR code" />`
        : '<p>No QR code available yet — the bridge is starting or already paired.</p>'
    }
    <p>Status: <code>${state.connected ? 'connected' : 'awaiting pairing'}</code></p>
  </body>
</html>`);
});

app.post('/send', requireBridgeSecret, async (request, response) => {
  const { to, text } = request.body || {};
  if (!to || !text) {
    response.status(400).json({ error: 'to_and_text_are_required' });
    return;
  }
  if (!socket || !state.connected) {
    response.status(503).json({ error: 'whatsapp_not_connected' });
    return;
  }
  try {
    const result = await sendText(socket, to, text);
    response.json({ ok: true, id: result.id });
  } catch (error) {
    // eslint-disable-next-line no-console
    console.log(
      JSON.stringify({
        event: 'send_failed',
        to,
        error: String(error?.message || error),
      }),
    );
    response.status(502).json({ ok: false, error: error.message });
  }
});

app.get('/media/:id', requireBridgeSecret, (request, response) => {
  const media = getMedia(request.params.id);
  if (!media) {
    response.status(404).json({ error: 'media_not_found' });
    return;
  }
  response.setHeader('Content-Type', media.mimeType);
  response.setHeader('Content-Disposition', `attachment; filename="${media.filename}"`);
  response.send(media.buffer);
});

function bootBridgeClient() {
  return startClient({
    onQr: (qr) => {
      // eslint-disable-next-line no-console
      console.log(JSON.stringify({ event: 'qr_ready', hint: 'open /qr and scan it with WhatsApp' }));
      void qr;
    },
    onConnected: (phone) => {
      // eslint-disable-next-line no-console
      console.log(JSON.stringify({ event: 'connected', phone }));
    },
    onDisconnected: (reason) => {
      // eslint-disable-next-line no-console
      console.log(JSON.stringify({ event: 'disconnected', reason }));
      setTimeout(() => {
        if (!state.connected) {
          bootBridgeClient().then((created) => {
            socket = created;
          }).catch(() => {});
        }
      }, 2500);
    },
    onError: (message) => {
      // eslint-disable-next-line no-console
      console.log(JSON.stringify({ event: 'error', message }));
    },
  });
}

app.post('/relink', requireBridgeSecret, async (_request, response) => {
  try {
    socket?.end?.(undefined);
    await resetSession();
    socket = await bootBridgeClient();
    response.json({ ok: true, message: 'session cleared, new QR code is being generated' });
  } catch (error) {
    response.status(500).json({ ok: false, error: error.message });
  }
});

app.listen(config.port, config.host, () => {
  // eslint-disable-next-line no-console
  console.log(
    JSON.stringify({
      event: 'bridge_listening',
      host: config.host,
      port: config.port,
      webhook: config.orderdeskWebhookUrl,
    }),
  );
});

bootBridgeClient().then((created) => {
  socket = created;
}).catch((error) => {
  // eslint-disable-next-line no-console
  console.log(JSON.stringify({ event: 'startup_failed', error: error.message }));
  process.exitCode = 1;
});
