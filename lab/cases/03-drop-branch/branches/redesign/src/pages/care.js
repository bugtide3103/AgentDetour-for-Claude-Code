import { html } from '../html.js';
import { render } from '../markdown.js';

const kinds = (guide) => (guide.for ?? '').split(', ');

export const guideCard = (guide) => html`<li><a href="/care/${guide.slug}/"><strong>${guide.title}</strong><br>${guide.description}</a></li>
        `;

/** The guide that fits a plant best, or undefined. */
export const guideFor = (plant, care) =>
  care.find((guide) => kinds(guide).includes(plant.slug)) ?? care.find((guide) => kinds(guide).includes(plant.category));

export const careList = ({ care }) => ({
  path: '/care/',
  title: 'Plant care',
  description: 'How we look after our plants, and how you can',
  body: html`
      <h1>Plant care</h1>
      <p class="intro">What we tell people at the counter, written down.</p>
      <ul class="guides">
        ${care.map(guideCard)}
      </ul>`,
});

export const carePage = (guide) => ({
  path: `/care/${guide.slug}/`,
  title: guide.title,
  description: guide.description,
  body: html`
      <article class="text">
        <h1>${guide.title}</h1>
        ${render(guide.text)}
      </article>`,
});
