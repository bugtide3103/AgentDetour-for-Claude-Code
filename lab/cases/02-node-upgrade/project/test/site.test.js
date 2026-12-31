import assert from 'node:assert/strict';
import http from 'node:http';
import test from 'node:test';
import { sign } from '../src/payments.js';
import { asStudio, orderForm, PNG, startSite } from './helpers.js';

const place = async (site, form = orderForm()) => {
  const response = await site('/api/orders', { method: 'POST', body: form });
  return { status: response.status, ...(await response.json()) };
};

test('every page and script loads', async (t) => {
  const { site } = await startSite(t);
  for (const page of ['/', '/order', '/style.css', '/index.js', '/order.js', '/studio.js', '/api/sizes', '/health']) {
    assert.equal((await site(page)).status, 200, page);
  }
  assert.equal((await site('/src/server.js')).status, 404);
});

test('a customer orders and follows the order', async (t) => {
  const { site } = await startSite(t);
  const order = await place(site);
  assert.equal(order.status, 201);
  const view = await (await site(`/api/orders/${order.id}?key=${order.key}`)).json();
  assert.equal(view.status, 'waiting');
  assert.equal(view.pet, 'Biscuit');
  assert.equal((await site(`/api/orders/${order.id}?key=wrong`)).status, 404);
});

test('orders without a proper photo are refused', async (t) => {
  const { site } = await startSite(t);
  assert.equal((await place(site, orderForm({}, null))).status, 400);
  assert.equal((await place(site, orderForm({}, Buffer.from('<html>')))).status, 400);
  assert.deepEqual(await (await site('/api/studio/orders?all=1', { headers: asStudio })).json(), []);
});

test('two orders at the same time get their own number', async (t) => {
  const { site } = await startSite(t);
  const orders = await Promise.all([place(site), place(site), place(site)]);
  assert.deepEqual(orders.map((order) => order.id).sort(), [4001, 4002, 4003]);
});

test('the studio sees the photo and moves the order along', async (t) => {
  const { site } = await startSite(t);
  const { id } = await place(site);
  const photo = await site(`/api/studio/orders/${id}/photo`, { headers: asStudio });
  assert.equal(photo.headers.get('content-type'), 'image/png');
  assert.deepEqual(Buffer.from(await photo.arrayBuffer()), PNG);

  const move = (status) => site(`/api/studio/orders/${id}/status`, { method: 'POST', headers: asStudio, body: JSON.stringify({ status }) });
  assert.deepEqual((await (await move('painting')).json()).next, ['finished']);
  assert.equal((await move('delivered')).status, 400);
});

test('the studio needs the password', async (t) => {
  const { site } = await startSite(t);
  const wrong = { Authorization: `Basic ${Buffer.from('marta:nope').toString('base64')}` };
  for (const path of ['/studio', '/api/studio/orders', '/api/studio/orders/4001/photo']) {
    assert.equal((await site(path)).status, 401, path);
    assert.equal((await site(path, { headers: wrong })).status, 401, path);
  }
});

test('a payment only counts when Paylane signed it', async (t) => {
  const paylane = http.createServer((request, response) => response.end('{"url": "https://pay.example/c/1"}'));
  await new Promise((resolve) => paylane.listen(0, '127.0.0.1', resolve));
  t.after(() => paylane.close());
  const { site } = await startSite(t, { PAY_URL: `http://127.0.0.1:${paylane.address().port}`, PAY_KEY: 'pk', PAY_WEBHOOK_SECRET: 'whsec' });

  const { id, key, payUrl } = await place(site);
  assert.equal(payUrl, 'https://pay.example/c/1');
  const status = async () => (await (await site(`/api/orders/${id}?key=${key}`)).json()).status;
  const body = JSON.stringify({ type: 'payment.succeeded', reference: String(id) });
  const send = (signature) => site('/webhooks/payment', { method: 'POST', headers: { 'X-Paylane-Signature': signature }, body });
  assert.equal((await send('forged')).status, 403);
  assert.equal(await status(), 'unpaid');
  assert.equal((await send(sign(body, 'whsec'))).status, 200);
  assert.equal(await status(), 'waiting');
  assert.equal((await send(sign(body, 'whsec'))).status, 200); // Paylane sends it twice now and then
});
