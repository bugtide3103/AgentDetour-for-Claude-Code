import { CATEGORIES } from '../catalogue.js';
import { html } from '../html.js';
import { newsItem } from './news.js';

export function home({ plants, news }) {
  const count = (category) => plants.filter((plant) => plant.category === category).length;
  return {
    path: '/',
    title: 'Fernway Nursery',
    description: 'Trees, shrubs and perennials, grown on the hill behind the shop',
    body: html`
      <h1>Grown on the hill behind the shop</h1>
      <p class="intro">Trees, shrubs and perennials since 1987. Look around, reserve what you like, and collect it at the shop.</p>
      <form action="/plants/" class="search">
        <input type="search" name="search" placeholder="Hydrangea, hedge, bees..." aria-label="Search our plants">
        <button>Search</button>
      </form>
      <ul class="categories">
        ${Object.entries(CATEGORIES).map(([category, label]) => html`<li><a href="/plants/?category=${category}">${label} <small>${count(category)}</small></a></li>
        `)}
      </ul>
      <h2>News</h2>
      ${news.slice(0, 2).map(newsItem)}`,
  };
}
