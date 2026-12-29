import assert from 'node:assert/strict';
import test from 'node:test';
import { buildSprite, toSymbol } from '../build.js';

test('an icon becomes a symbol', () => {
  assert.equal(toSymbol('dot', '<svg viewBox="0 0 24 24"><circle r="2"/></svg>'), '<symbol id="dot" viewBox="0 0 24 24"><circle r="2"/></symbol>');
  assert.throws(() => toSymbol('broken', '<p>'));
});

test('every icon is in the sprite', async () => {
  const sprite = await buildSprite('icons');
  assert.equal(sprite.match(/<symbol /g).length, 48);
});
