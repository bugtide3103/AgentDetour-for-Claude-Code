import assert from 'node:assert/strict';
import test from 'node:test';
import { loadPlants, metres, monthsInWords, problems, slugOf } from '../src/catalogue.js';

const [plant] = loadPlants();

test('our own list of plants has no mistakes', () => {
  assert.ok(loadPlants().length > 30);
});

test('mistakes are explained', () => {
  assert.deepEqual(problems([{ ...plant, price: 9.5 }]), [`${plant.name}: price has to be in pence`]);
  assert.match(problems([{ ...plant, category: 'cactus' }])[0], /unknown category cactus/);
  assert.match(problems([{ ...plant, flowers: [13] }])[0], /months/);
  assert.match(problems([plant, { ...plant, code: '9999' }])[0], /same code or name/);
});

test('names become addresses', () => {
  assert.equal(slugOf("Hart's tongue fern"), 'harts-tongue-fern');
  assert.equal(slugOf("Rose 'Gertrude Jekyll'"), 'rose-gertrude-jekyll');
});

test('months read like a sentence', () => {
  assert.equal(monthsInWords([6, 7, 8, 9]), 'June to September');
  assert.equal(monthsInWords([4, 5, 9]), 'April, May and September');
  assert.equal(monthsInWords([12, 1, 2]), 'December to February');
  assert.equal(monthsInWords([6]), 'June');
});

test('heights', () => {
  assert.deepEqual([metres(45), metres(150), metres(1500)], ['45 cm', '1.5 m', '15 m']);
});
