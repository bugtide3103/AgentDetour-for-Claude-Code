import { bannerFor } from './banner.js';
import { html, json } from './html.js';

const MENU = { '/plants/': 'Plants', '/care/': 'Plant care', '/news/': 'News', '/about/': 'About us', '/visit/': 'Visit' };

/** The page around the content. Every page gets the opening hours, for the line at the bottom. */
export function layout({ title, description = '', path, hours, body, scripts = [], today = new Date() }) {
  const banner = bannerFor(today);
  return html`<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>${path === '/' ? title : `${title} - Fernway Nursery`}</title>
    <meta name="description" content="${description}">
    <link rel="stylesheet" href="/style.css">
    <link rel="alternate" type="application/rss+xml" title="News from Fernway Nursery" href="/feed.xml">
    <script type="application/json" id="hours">${json(hours)}</script>
    ${['menu.js', 'open-now.js', 'basket.js', ...scripts].map((script) => html`<script type="module" src="/${script}"></script>
    `)}
  </head>
  <body>
    <a class="skip" href="#content">Skip to the content</a>
    ${banner && html`<aside class="banner">${banner.text} <a href="${banner.link}">${banner.label}</a></aside>`}
    <header>
      <div class="bar">
        <a class="name" href="/">Fernway</a>
        <button id="menu" aria-expanded="false">Menu</button>
        <nav>
          ${Object.entries(MENU).map(([link, label]) => html`<a href="${link}"${path.startsWith(link) && html` aria-current="page"`}>${label}</a>
          `)}<a href="/basket/">Basket <span id="basket-count"></span></a>
        </nav>
      </div>
    </header>
    <main id="content">
${body}
    </main>
    <footer>
      <p id="open-now"></p>
      <p>Mill Lane, Easton. Call 555 010 1987. <a href="/delivery/">Collecting and delivery</a></p>
    </footer>
  </body>
</html>
`;
}
