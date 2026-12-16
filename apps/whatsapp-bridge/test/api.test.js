/**
 * Integration-style tests for the bridge HTTP API.
 *
 * The Baileys client is not started here: the API is exercised with the
 * WhatsApp session unavailable, which is exactly the state a presenter sees
 * before scanning the QR code.
 *
 * Run with: npm test
 */
import assert from 'node:assert/strict';
import { test } from 'node:test';

const baseUrl = process.env.BRIDGE_TEST_URL || 'http://127.0.0.1:8787';

async function get(path) {
  const response = await fetch(`${baseUrl}${path}`);
  return { status: response.status, body: await response.text() };
}

test('the health endpoint reports the bridge state', async () => {
  const { status, body } = await get('/health');
  assert.equal(status, 200);
  const payload = JSON.parse(body);
  assert.equal(typeof payload.connected, 'boolean');
  assert.ok(payload.status);
});

test('the pairing page renders a scannable QR code', async () => {
  const { status, body } = await get('/pairing');
  assert.equal(status, 200);
  assert.match(body, /Pair a phone with OrderDesk/);
  assert.match(body, /data:image\/png;base64,/);
});

test('sending without a linked session is rejected instead of hanging', async () => {
  const response = await fetch(`${baseUrl}/send`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ to: '6281234567890', text: 'halo' }),
  });
  const payload = await response.json();
  assert.ok([400, 503].includes(response.status));
  assert.ok(payload.error);
});
