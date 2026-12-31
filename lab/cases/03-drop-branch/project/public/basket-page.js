import { empty, read, set } from './basket.js';
import { niceDay, openDays } from './hours.js';

const form = document.querySelector('#reserve');
const lines = document.querySelector('#lines');
const problem = document.querySelector('#problem');
const pounds = (pence) => `£${(pence / 100).toFixed(2)}`;

const [plants, stock] = await Promise.all(['/catalogue.json', '/api/stock'].map(async (url) => (await fetch(url)).json()));
const hours = JSON.parse(document.querySelector('#hours').textContent);
for (const day of openDays(hours, new Date(), 12)) form.day.append(new Option(niceDay(day), day));

function line(plant, count) {
  const row = document.createElement('tr');
  const number = Object.assign(document.createElement('input'), { type: 'number', min: 0, max: Math.min(50, stock[plant.slug] ?? 0), value: count });
  number.setAttribute('aria-label', `How many: ${plant.name}`);
  number.addEventListener('change', () => {
    set(plant.slug, Math.max(0, Math.floor(number.valueAsNumber || 0)));
    show();
  });
  const link = Object.assign(document.createElement('a'), { href: `/plants/${plant.slug}/`, textContent: plant.name });
  for (const content of [link, number, pounds(plant.price * count)]) row.insertCell().append(content);
  return row;
}

function show() {
  const basket = read();
  const chosen = plants.filter((plant) => basket[plant.slug]);
  lines.replaceChildren(...chosen.map((plant) => line(plant, basket[plant.slug])));
  document.querySelector('#total').textContent = pounds(chosen.reduce((sum, plant) => sum + plant.price * basket[plant.slug], 0));
  form.hidden = !chosen.length;
  document.querySelector('#empty').hidden = chosen.length > 0;
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  problem.textContent = '';
  const items = Object.entries(read()).map(([slug, count]) => ({ slug, count }));
  const response = await fetch('/api/reservations', { method: 'POST', body: JSON.stringify({ ...Object.fromEntries(new FormData(form)), items }) });
  const result = await response.json();
  if (response.ok) {
    empty();
    location.href = `/reservation/?id=${result.id}&key=${result.key}`;
  } else {
    problem.textContent = result.error;
  }
});

show();
