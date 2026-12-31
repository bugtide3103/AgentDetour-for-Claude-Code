import { CATEGORIES, LIGHT, metres, monthsInWords, pounds } from '../catalogue.js';
import { draw } from '../drawing.js';
import { html } from '../html.js';

export function plantPage(plant) {
  const facts = {
    Light: plant.light.map((light) => LIGHT[light]).join(', '),
    'Grows to': metres(plant.height),
    Flowers: plant.flowers.length ? monthsInWords(plant.flowers) : 'Grown for its leaves or fruit',
    'In winter': plant.evergreen ? 'Stays green' : 'Loses its leaves',
  };
  return {
    path: `/plants/${plant.slug}/`,
    title: plant.name,
    description: plant.text,
    scripts: ['stock.js'],
    body: html`
      <p><a href="/plants/?category=${plant.category}">${CATEGORIES[plant.category]}</a></p>
      <article class="one-plant">
        ${draw(plant)}
        <div>
          <h1>${plant.name}</h1>
          <p><em>${plant.latin}</em></p>
          <p>${plant.text}</p>
          <dl>
            ${Object.entries(facts).map(([name, value]) => html`<dt>${name}</dt><dd>${value}</dd>
            `)}
          </dl>
          <p class="price">${pounds(plant.price)}</p>
          <button data-add="${plant.slug}">Put in basket</button>
          <p id="stock" role="status"></p>
        </div>
      </article>`,
  };
}
