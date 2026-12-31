import assert from 'node:assert/strict';
import test from 'node:test';
import { compose } from '../src/emails.js';
import { format } from '../src/mail.js';

const items = [{ slug: 'hellebore', name: 'Hellebore', price: 950, count: 2 }];
const reservation = { id: 1001, key: 'abc', name: 'Ola <b>Berg', email: 'ola@mail.example', day: '2026-05-16', items };

test('the HTML has the same facts as the text, and is escaped', () => {
  const { html } = compose('new', reservation, 'https://fernway.example');
  assert.ok(html.includes('Hello Ola &lt;b&gt;Berg,'));
  assert.ok(html.includes('£19.00'));
  assert.ok(html.includes('/reservation/?id=1001&amp;key=abc'));
  assert.ok(!compose('cancelled', reservation, '').html.includes('/reservation/'));
});

test('an email has both versions, the text first', () => {
  const message = format(compose('ready', reservation, 'https://fernway.example'), 'shop@fernway.example');
  const [, boundary] = message.match(/boundary="([^"]+)"/);
  assert.equal(message.split(`--${boundary}`).length, 4);
  assert.ok(message.indexOf('text/plain') < message.indexOf('text/html'));
});
