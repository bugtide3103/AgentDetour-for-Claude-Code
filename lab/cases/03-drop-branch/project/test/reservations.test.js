import assert from 'node:assert/strict';
import test from 'node:test';
import { openDays } from '../public/hours.js';
import { readExport } from '../scripts/import-stock.js';
import { due } from '../scripts/reminders.js';
import { loadSite } from '../src/build.js';
import { compose } from '../src/emails.js';
import { format } from '../src/mail.js';
import { openReservations, Refused } from '../src/reservations.js';
import { temporaryFolder } from './helpers.js';

const site = loadSite();
const now = new Date(2026, 4, 12, 11);
const [day] = openDays(site.hours, now, 1);
const form = { name: 'Ola Berg', email: 'ola@mail.example', day, items: [{ slug: 'hellebore', count: 2 }] };

async function open(t, stock = { hellebore: 3 }) {
  const reservations = openReservations(await temporaryFolder(t));
  await reservations.setStock(stock);
  return { reservations, add: (change = {}) => reservations.add({ ...form, ...change }, { ...site, now }) };
}

test('reserved plants are no longer available', async (t) => {
  const { reservations, add } = await open(t);
  const reservation = await add();
  assert.deepEqual(await reservations.available(), { hellebore: 1 });
  await assert.rejects(add(), /only have 1 left/);
  await reservations.move(reservation.id, 'cancelled');
  assert.deepEqual(await reservations.available(), { hellebore: 3 });
});

test('two people cannot reserve the last plant', async (t) => {
  const { add } = await open(t, { hellebore: 2 });
  const results = await Promise.allSettled([add(), add()]);
  assert.deepEqual(results.map((result) => result.status), ['fulfilled', 'rejected']);
});

test('bad reservations are refused', async (t) => {
  const { add } = await open(t, { hellebore: 99 });
  const bad = [{ name: ' ' }, { email: 'ola' }, { email: 'a@b.example, c@d.example' }, { day: '2026-05-18' }, { day: '2020-01-01' }, { items: [] }, { items: 'x' }];
  for (const count of [0, -1, 1.5, 51, '2']) bad.push({ items: [{ slug: 'hellebore', count }] });
  bad.push({ items: [{ slug: 'constructor', count: 1 }] });
  for (const change of bad) await assert.rejects(add(change), Refused, JSON.stringify(change));
});

test('steps can not be skipped', async (t) => {
  const { reservations, add } = await open(t);
  const { id } = await add();
  await assert.rejects(reservations.move(id, 'collected'), Refused);
  await reservations.move(id, 'ready');
  assert.equal((await reservations.move(id, 'collected')).history.length, 3);
  assert.equal(await reservations.move(9999, 'ready'), undefined);
});

test('a reminder after five days, back on sale after seven', () => {
  const ready = { status: 'ready', history: [{ status: 'ready', at: '2026-05-01T10:00:00Z' }] };
  const on = (date) => due(ready, new Date(`2026-05-${date}T11:00:00Z`));
  assert.deepEqual([on('05'), on('06'), on('07'), on('08')], [null, 'reminder', null, 'cancelled']);
  assert.equal(due({ ...ready, status: 'collected' }, new Date()), null);
});

test('the email has the plants, the total and the link', async (t) => {
  const { add } = await open(t);
  const reservation = await add();
  const text = format(compose('new', reservation, 'https://fernway.example'), 'shop@fernway.example');
  assert.match(text, /^To: ola@mail\.example$/m);
  assert.match(text, /2 x Hellebore, £9\.50/);
  assert.match(text, /Total: £19\.00/);
  assert.ok(text.includes(`/reservation/?id=1001&key=${reservation.key}`));
  assert.equal(compose('collected', reservation, ''), null);
});

test('the export of the till', () => {
  const text = 'code;description;stock\r\n1023;HELLEBORE 2L;14\r\n1042;MALE FERN;-2\r\n7001;TERRACOTTA POT;40\r\n';
  assert.deepEqual(readExport(text, site.plants), { hellebore: 14, 'male-fern': 0 });
});
