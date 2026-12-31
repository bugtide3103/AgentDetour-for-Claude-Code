import assert from 'node:assert/strict';
import { readdir, readFile } from 'node:fs/promises';
import path from 'node:path';
import test from 'node:test';
import { exportDelivered } from '../scripts/export-delivered.js';
import { summarize } from '../scripts/summary.js';
import { move, newOrder } from '../src/orders.js';
import { savePhoto } from '../src/photos.js';
import { openStore } from '../src/store.js';
import { CUSTOMER, PNG, temporaryConfig } from './helpers.js';

const at = new Date('2026-03-09');
const upTo = (...steps) => steps.reduce((order, status) => move(order, status, at), newOrder(CUSTOMER, at));

test('only delivered orders are archived', async (t) => {
  const config = await temporaryConfig(t);
  const store = openStore(config.dataDir);
  for (const order of [upTo('waiting', 'painting', 'finished', 'delivered'), upTo('waiting')]) {
    const saved = await store.create(order);
    const photo = await savePhoto(config.uploadsDir, saved, PNG, at);
    await store.update(saved.id, (current) => ({ ...current, photo }));
  }

  assert.deepEqual(await exportDelivered(config), [4001]);
  assert.deepEqual(await readFile(path.join(config.exportDir, '2026', '4001-biscuit.png')), PNG);
  assert.deepEqual(await readdir(path.join(config.uploadsDir, '2026-03')), ['4002-biscuit.png']);
  assert.equal((await store.get(4001)).photo, null);
  assert.deepEqual(await exportDelivered(config), []);
});

test('the summary counts paid orders of that month', () => {
  const text = summarize([upTo('waiting'), upTo('waiting', 'cancelled'), upTo()], '2026-03');
  assert.match(text, /Small\s+1\s+€95\.00/);
  assert.match(text, /Total\s+1\s+€95\.00/);
  assert.match(text, /VAT €7\.84/);
});
