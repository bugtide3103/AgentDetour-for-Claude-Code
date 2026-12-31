// Finds links to pages and files that don't exist in dist/
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import path from 'node:path';

const pages = readdirSync('dist', { recursive: true }).filter((file) => file.endsWith('.html'));
const broken = [];
for (const page of pages) {
  const text = readFileSync(path.join('dist', page), 'utf8');
  for (const [, link] of text.matchAll(/(?:href|src)="(\/[^"?#]*)/g)) {
    const target = path.join('dist', link, link.endsWith('/') ? 'index.html' : '');
    if (!existsSync(target)) broken.push(`${page} links to ${link}`);
  }
}
if (broken.length) {
  console.error(broken.join('\n'));
  process.exit(1);
}
console.log(`Checked ${pages.length} pages, all links work`);
