import { api, euros, fields, make, nice, say } from './api.js';

const form = document.querySelector('#join');
const PEOPLE = { small: 'one or two people', medium: 'three or four people', large: 'a house full' };

const week = await api('week');
document.querySelector('#week').textContent = `In the box of ${nice(week.day)}`;
document.querySelector('#vegetables').append(
  ...week.vegetables.map(({ name, farm }) => make('li', {}, make('strong', { textContent: name }), farm)),
);
document.querySelector('#sizes').append(
  ...Object.entries(week.prices).map(([size, price]) =>
    make('label', { className: 'choice' }, make('input', { type: 'radio', name: 'size', value: size, required: true }), `${size}, ${euros(price)} for ${PEOPLE[size]}`)),
);

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const result = await api('join', fields(form));
  if (!result) return;
  form.reset();
  say(`Welcome! Your first box comes on ${nice(result.first_box)}. We sent you an email with the link to your own page.`);
});
