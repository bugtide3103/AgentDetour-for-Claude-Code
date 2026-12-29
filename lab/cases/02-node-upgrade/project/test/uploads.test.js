import assert from 'node:assert/strict';
import { mkdtemp, readFile, rm } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { priceOf } from '../src/sizes.js';
import { photoName, savePhoto } from '../src/uploads.js';

test('photo names are safe to use as file names', () => {
  assert.equal(photoName(7, 'Mr. Whiskers', 'image/png'), '7-mr-whiskers.png');
  assert.equal(photoName(8, '../../etc', 'image/jpeg'), '8-etc.jpg');
  assert.throws(() => photoName(9, 'Rex', 'text/html'), TypeError);
});

test('photos are stored by month', async () => {
  const root = await mkdtemp(path.join(os.tmpdir(), 'pawprint-'));
  try {
    const file = await savePhoto(root, 7, 'Luna', 'image/png', Buffer.from('x'), new Date('2026-03-09'));
    assert.equal(path.relative(root, file), path.join('2026-03', '7-luna.png'));
    assert.equal(await readFile(file, 'utf8'), 'x');
  } finally {
    await rm(root, { recursive: true });
  }
});

test('prices come from sizes.json', () => {
  assert.equal(priceOf('small'), 9500);
  assert.throws(() => priceOf('huge'), RangeError);
});
