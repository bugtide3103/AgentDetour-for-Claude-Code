import { CATEGORIES, LIGHT, MONTHS, pounds } from '../catalogue.js';
import { draw } from '../drawing.js';
import { html } from '../html.js';

export function plantCard(plant) {
  const words = [plant.name, plant.latin, CATEGORIES[plant.category], plant.text].join(' ').toLowerCase();
  return html`<li class="plant" data-words="${words}" data-category="${plant.category}" data-light="${plant.light.join(' ')}" data-months="${plant.flowers.join(' ')}" data-evergreen="${plant.evergreen}">
          <a href="/plants/${plant.slug}/">${draw(plant)}<strong>${plant.name}</strong> <em>${plant.latin}</em> <span>${pounds(plant.price)}</span></a>
        </li>
        `;
}

const options = (entries) => entries.map(([value, label]) => html`<option value="${value}">${label}</option>`);

export function plantList({ plants }) {
  return {
    path: '/plants/',
    title: 'Our plants',
    description: `${plants.length} plants to reserve and collect`,
    scripts: ['plants.js'],
    body: html`
      <h1>Our plants</h1>
      <form id="filters">
        <label>Search <input type="search" name="search"></label>
        <label>Kind <select name="category"><option value="">All</option>${options(Object.entries(CATEGORIES))}</select></label>
        <label>Light <select name="light"><option value="">Any</option>${options(Object.entries(LIGHT))}</select></label>
        <label>Flowers in <select name="month"><option value="">Any month</option>${options(MONTHS.map((month, i) => [i + 1, month]))}</select></label>
        <label class="check"><input type="checkbox" name="evergreen" value="true"> Green all year</label>
      </form>
      <p id="count" role="status">${plants.length} plants</p>
      <ul class="plants">
        ${plants.map(plantCard)}
      </ul>`,
  };
}
