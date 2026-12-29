import assert from 'node:assert/strict';
import test from 'node:test';
import { toHtml } from '../src/markdown.js';

test('headings, text and links', () => {
  assert.equal(toHtml('# Hi\n\nSee [visit](/visit)'), '<h1>Hi</h1>\n<p>See <a href="/visit">visit</a></p>');
});

test('lists', () => {
  assert.equal(toHtml('- *one*\n- **two**'), '<ul><li><em>one</em></li><li><strong>two</strong></li></ul>');
});

test('HTML is escaped', () => {
  assert.equal(toHtml('<script>'), '<p>&lt;script&gt;</p>');
});
