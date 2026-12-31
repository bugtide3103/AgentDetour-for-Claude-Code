import { cpSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { loadPlants } from './catalogue.js';
import { html, raw } from './html.js';
import { layout } from './layout.js';
import { parse, render } from './markdown.js';
import { basket, reservation, staff } from './pages/basket.js';
import { home } from './pages/home.js';
import { feed, newsList, newsPage } from './pages/news.js';
import { plantPage } from './pages/plant.js';
import { plantList } from './pages/plants.js';
import { visit } from './pages/visit.js';

const readContent = (folder) =>
  readdirSync(folder)
    .filter((file) => file.endsWith('.md'))
    .map((file) => ({ slug: file.slice(0, -3), ...parse(readFileSync(path.join(folder, file), 'utf8')) }));

export function loadSite() {
  return {
    plants: loadPlants(),
    hours: JSON.parse(readFileSync('data/hours.json', 'utf8')),
    pages: readContent('content'),
    news: readContent('content/news').sort((a, b) => b.date.localeCompare(a.date)),
  };
}

const article = ({ slug, title, description, text }) => ({
  path: `/${slug}/`,
  title,
  description,
  body: html`
      <article>
        <h1>${title}</h1>
        ${render(text)}
      </article>`,
});

const notFound = {
  path: '/404.html',
  title: 'Nothing grows here',
  body: html`
      <h1>Nothing grows here</h1>
      <p>This page doesn't exist, or it moved. Try <a href="/plants/">our plants</a>.</p>`,
};

/** Every page of the site, as it goes into layout(). */
export const allPages = (site) => [
  home(site),
  plantList(site),
  ...site.plants.map(plantPage),
  newsList(site),
  ...site.news.map(newsPage),
  visit(site),
  ...site.pages.map(article),
  basket(),
  reservation(),
  staff(),
  notFound,
];

const PRIVATE = ['/basket/', '/reservation/', '/staff/', '/404.html'];

const sitemap = (pages, baseUrl) =>
  raw(`<?xml version="1.0" encoding="utf-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${pages.filter((page) => !PRIVATE.includes(page.path)).map((page) => `  <url><loc>${baseUrl}${page.path}</loc></url>`).join('\n')}
</urlset>
`);

/** Write the whole site to a folder. Returns the number of pages. */
export function build(folder = 'dist', baseUrl = 'https://fernway.example') {
  const site = loadSite();
  const pages = allPages(site);
  const write = (file, text) => {
    const target = path.join(folder, file);
    mkdirSync(path.dirname(target), { recursive: true });
    writeFileSync(target, String(text));
  };
  rmSync(folder, { recursive: true, force: true });
  cpSync('public', folder, { recursive: true });
  for (const page of pages) write(page.path.endsWith('/') ? `${page.path}index.html` : page.path, layout({ hours: site.hours, ...page }));
  write('catalogue.json', JSON.stringify(site.plants.map(({ slug, name, price }) => ({ slug, name, price }))));
  write('feed.xml', feed(site, baseUrl));
  write('sitemap.xml', sitemap(pages, baseUrl));
  return pages.length;
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) {
  console.log(`Wrote ${build()} pages to dist/`);
}
