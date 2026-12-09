/**
 * HTTP API of the OrderDesk WhatsApp Web bridge.
 *
 * Endpoints:
 *   GET  /health   bridge status and linked phone number
 *   GET  /qr       pairing QR code (PNG data URL + terminal representation)
 *   POST /send     send a text message to a WhatsApp number
 *   GET  /media/:id download an inbound media attachment (voice notes, images)
 *   POST /relink   clear the session so another phone number can be paired
 */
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

app.get('/health', (_request, response) => {
  response.json({
    status: state.connected ? 'connected' : state.qr ? 'awaiting_pairing' : 'starting',
    connected: state.connected,
    phone: state.phone,
    last_error: state.lastError,
    webhook_url: config.orderdeskWebhookUrl,
  });
});

app.get('/qr', (_request, response) => {
  if (!state.qr) {
    response.status(404).json({ error: 'no_active_qr', connected: state.connected });
    return;
  }
  response.json({ qr: state.qr, data_url: state.qrDataUrl });
});

app.post('/send', async (request, response) => {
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
    response.status(502).json({ ok: false, error: error.message });
  }
});

app.get('/media/:id', (request, response) => {
  const media = getMedia(request.params.id);
  if (!media) {
    response.status(404).json({ error: 'media_not_found' });
    return;
  }
  response.setHeader('Content-Type', media.mimeType);
  response.setHeader('Content-Disposition', `attachment; filename="${media.filename}"`);
  response.send(media.buffer);
});

app.post('/relink', async (_request, response) => {
  try {
    socket?.end?.(undefined);
    await resetSession();
    response.json({ ok: true, message: 'session cleared, restart the bridge to pair again' });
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

startClient({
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
  },
  onError: (message) => {
    // eslint-disable-next-line no-console
    console.log(JSON.stringify({ event: 'error', message }));
  },
}).then((created) => {
  socket = created;
}).catch((error) => {
  // eslint-disable-next-line no-console
  console.log(JSON.stringify({ event: 'startup_failed', error: error.message }));
  process.exitCode = 1;
});
