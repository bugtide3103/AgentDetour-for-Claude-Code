import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { build, loadSite } from '../src/build.js';
import { html, json } from '../src/html.js';
import { parse, render } from '../src/markdown.js';
import { temporaryFolder } from './helpers.js';

test('every plant gets a page and is in the sitemap', async (t) => {
  const folder = await temporaryFolder(t);
  build(folder);
  const sitemap = readFileSync(path.join(folder, 'sitemap.xml'), 'utf8');
  for (const plant of loadSite().plants) {
    assert.ok(readFileSync(path.join(folder, 'plants', plant.slug, 'index.html'), 'utf8').includes('<h1>'));
    assert.ok(sitemap.includes(`/plants/${plant.slug}/<`));
  }
  assert.ok(!sitemap.includes('/staff/'));
});

test('text is escaped, HTML is not', () => {
  const name = '<b>"Rose" & co</b>';
  assert.equal(String(html`<p>${name}${html`<i>${1}</i>`}${[false, null]}</p>`), '<p>&lt;b&gt;&quot;Rose&quot; &amp; co&lt;/b&gt;<i>1</i></p>');
  assert.equal(String(json({ a: '</script>' })), '{"a":"\\u003c/script>"}');
});

test('Markdown', () => {
  assert.equal(String(render('## Hi\n\n- **one**\n- [two](/visit/)')), '<h2>Hi</h2>\n<ul><li><strong>one</strong></li><li><a href="/visit/">two</a></li></ul>');
  assert.equal(String(render('[x](javascript:alert)')), '<p>[x](javascript:alert)</p>');
  assert.deepEqual(parse('---\ntitle: Peat: no thanks\n---\nText'), { title: 'Peat: no thanks', text: 'Text' });
});
