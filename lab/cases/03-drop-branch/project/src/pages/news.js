import { escape, html, raw } from '../html.js';
import { render } from '../markdown.js';

export const niceDate = (date) => new Date(`${date}T12:00`).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' });

export const newsItem = (item) => html`<article class="news">
        <h3><a href="/news/${item.slug}/">${item.title}</a></h3>
        <p>${item.text.trim().split('\n')[0]}</p>
        <p><small>${item.author}, ${niceDate(item.date)}</small></p>
      </article>
      `;

export const newsList = ({ news }) => ({
  path: '/news/',
  title: 'News',
  description: 'What is going on at the nursery',
  body: html`
      <h1>News</h1>
      ${news.map(newsItem)}`,
});

export const newsPage = (item) => ({
  path: `/news/${item.slug}/`,
  title: item.title,
  body: html`
      <article>
        <h1>${item.title}</h1>
        <p><small>${item.author}, ${niceDate(item.date)}</small></p>
        ${render(item.text)}
      </article>`,
});

export function feed({ news }, baseUrl) {
  const items = news.map((item) => `
    <item>
      <title>${escape(item.title)}</title>
      <link>${baseUrl}/news/${item.slug}/</link>
      <guid>${baseUrl}/news/${item.slug}/</guid>
      <pubDate>${new Date(`${item.date}T12:00:00Z`).toUTCString()}</pubDate>
    </item>`);
  return raw(`<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0">
  <channel>
    <title>Fernway Nursery</title>
    <link>${baseUrl}/</link>
    <description>News from the nursery</description>${items.join('')}
  </channel>
</rss>
`);
}
