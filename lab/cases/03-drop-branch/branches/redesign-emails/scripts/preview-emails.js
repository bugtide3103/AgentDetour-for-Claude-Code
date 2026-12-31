// Writes every kind of email to dist/emails/, to look at in a browser
import { mkdirSync, writeFileSync } from 'node:fs';
import { loadPlants } from '../src/catalogue.js';
import { compose } from '../src/emails.js';

const items = loadPlants().slice(3, 7).map(({ slug, name, price }, i) => ({ slug, name, price, count: i + 1 }));
const reservation = { id: 1001, key: 'preview', name: 'Test Customer', email: 'test@mail.example', day: '2026-05-16', items };

mkdirSync('dist/emails', { recursive: true });
for (const kind of ['new', 'ready', 'reminder', 'cancelled']) {
  writeFileSync(`dist/emails/${kind}.html`, compose(kind, reservation, 'http://localhost:8080').html);
}
console.log('Open dist/emails/new.html, ready.html, reminder.html and cancelled.html');
