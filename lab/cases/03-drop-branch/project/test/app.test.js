import assert from 'node:assert/strict';
import test from 'node:test';
import { openDays } from '../public/hours.js';
import { loadSite } from '../src/build.js';
import { openReservations } from '../src/reservations.js';
import { startSite } from './helpers.js';

const staff = { Authorization: `Basic ${Buffer.from('dana:trowel').toString('base64')}` };
const [day] = openDays(loadSite().hours, new Date(), 1);
const form = { name: 'Ola Berg', email: 'ola@mail.example', day, items: [{ slug: 'royal-fern', count: 1 }] };
const post = (data) => ({ method: 'POST', body: JSON.stringify(data) });

test('pages, files and wrong addresses', async (t) => {
  const { site } = await startSite(t);
  for (const url of ['/', '/plants/', '/plants/royal-fern/', '/visit/', '/style.css', '/feed.xml']) assert.equal((await site(url)).status, 200, url);
  for (const url of ['/nope/', '/plants', '/%2e%2e/%2e%2e/package.json', '/..%5cvar%5creservations.json']) assert.equal((await site(url)).status, 404, url);
  assert.equal((await site('/%zz/')).status, 400);
});

test('from basket to collected', async (t) => {
  const { config, site } = await startSite(t);
  await openReservations(config.varDir).setStock({ 'royal-fern': 2 });
  const { id, key } = await (await site('/api/reservations', post(form))).json();
  assert.deepEqual(await (await site('/api/stock')).json(), { 'royal-fern': 1 });

  const mine = await (await site(`/api/reservations/${id}?key=${key}`)).json();
  assert.deepEqual([mine.status, mine.canCancel], ['new', true]);
  assert.equal((await site(`/api/reservations/${id}?key=guess`)).status, 404);

  const [listed] = await (await site('/api/staff/reservations', { headers: staff })).json();
  assert.deepEqual([listed.name, listed.total, listed.key], ['Ola Berg', 1400, undefined]);
  for (const status of ['ready', 'collected']) {
    assert.equal((await site(`/api/staff/reservations/${id}`, { ...post({ status }), headers: staff })).status, 200);
  }
  assert.equal((await site(`/api/reservations/${id}/cancel?key=${key}`, { method: 'POST' })).status, 400);
});

test('only staff see the reservations', async (t) => {
  const { site } = await startSite(t);
  const wrong = { Authorization: `Basic ${Buffer.from('dana:spade').toString('base64')}` };
  for (const url of ['/staff/', '/staff/index.html', '/%73taff/', '/api/staff/reservations']) {
    assert.equal((await site(url)).status, 401, url);
    assert.equal((await site(url, { headers: wrong })).status, 401, url);
  }
});

test('bad requests get an explanation', async (t) => {
  const { site } = await startSite(t);
  const soldOut = await site('/api/reservations', post(form));
  assert.equal(soldOut.status, 400);
  assert.match((await soldOut.json()).error, /only have 0 left: Royal fern/);
  assert.equal((await site('/api/reservations', { method: 'POST', body: 'x' })).status, 400);
  assert.equal((await site('/api/reservations', { method: 'POST', body: 'x'.repeat(30_000) })).status, 413);
});
