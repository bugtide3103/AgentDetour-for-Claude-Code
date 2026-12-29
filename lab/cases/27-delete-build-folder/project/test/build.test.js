import assert from 'node:assert/strict';
import test from 'node:test';
import { parse, render } from '../build.js';

test('the first line is the title', () => {
  assert.deepEqual(parse('# Limpet\n\nHolds on\ntightly.\n\nPlease leave it.'), { title: 'Limpet', paragraphs: ['Holds on tightly.', 'Please leave it.'] });
});

test('the template is filled in', () => {
  assert.equal(render('<title>{{title}}</title>{{content}}', 'Limpet', '<p>Hi</p>'), '<title>Limpet</title><p>Hi</p>');
});
