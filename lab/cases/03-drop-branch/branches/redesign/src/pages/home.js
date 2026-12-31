import { CATEGORIES, MONTHS } from '../catalogue.js';
import { html } from '../html.js';
import { guideCard } from './care.js';
import { newsItem } from './news.js';
import { plantCard } from './plants.js';

export function home({ plants, news, care }, today = new Date()) {
  const month = today.getMonth() + 1;
  const inFlower = plants.filter((plant) => plant.flowers.includes(month));
  return {
    path: '/',
    title: 'Fernway Nursery',
    description: 'Trees, shrubs and perennials, grown on the hill behind the shop',
    body: html`
      <h1>Grown on the hill behind the shop</h1>
      <p class="intro">Trees, shrubs and perennials since 1987. Reserve what you like, and collect it when it suits you.</p>
      <form action="/plants/" class="search">
        <input type="search" name="search" placeholder="Hydrangea, hedge, bees..." aria-label="Search our plants">
        <button>Search</button>
      </form>
      ${inFlower.length > 0 && html`<h2>In flower in ${MONTHS[month - 1]}</h2>
      <ul class="plants">
        ${inFlower.slice(0, 4).map(plantCard)}
      </ul>
      <p><a href="/plants/?month=${month}">Everything that flowers now</a></p>`}
      <h2>What are you looking for?</h2>
      <ul class="categories">
        ${Object.entries(CATEGORIES).map(([category, label]) => html`<li><a href="/plants/?category=${category}">${label}</a></li>
        `)}
      </ul>
      <h2>Keep it alive</h2>
      <ul class="guides">
        ${care.slice(0, 3).map(guideCard)}
      </ul>
      <h2>News</h2>
      ${news.slice(0, 2).map(newsItem)}`,
  };
}
