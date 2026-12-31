import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import test from 'node:test';
import { InvalidPhoto, photoName, savePhoto, typeOf } from '../src/photos.js';
import { PNG, temporaryConfig } from './helpers.js';

test('the type comes from the file itself', () => {
  assert.equal(typeOf(PNG), 'png');
  assert.equal(typeOf(Buffer.from([0xff, 0xd8, 0xff, 0xe0])), 'jpg');
  assert.equal(typeOf(Buffer.from('RIFF0000WEBPVP8 ')), 'webp');
  assert.throws(() => typeOf(Buffer.from('<svg onload="alert(1)">')), InvalidPhoto);
});

test('names are safe to use as file names', () => {
  assert.equal(photoName(7, 'Mr. Whiskers', 'png'), '7-mr-whiskers.png');
  assert.equal(photoName(8, '../../etc', 'jpg'), '8-etc.jpg');
  assert.equal(photoName(9, '🐶', 'jpg'), '9-pet.jpg');
});

test('photos are stored by month, unchanged and never overwritten', async (t) => {
  const { uploadsDir } = await temporaryConfig(t);
  const order = { id: 7, pet: 'Luna' };
  const saved = await savePhoto(uploadsDir, order, PNG, new Date('2026-03-09'));
  assert.equal(saved, '2026-03/7-luna.png');
  assert.deepEqual(await readFile(path.join(uploadsDir, saved)), PNG);
  await assert.rejects(savePhoto(uploadsDir, order, PNG, new Date('2026-03-09')), { code: 'EEXIST' });
});
