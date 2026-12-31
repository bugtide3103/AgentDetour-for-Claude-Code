import { api, iso, make, niceDay, time } from './api.js';

const $ = (id) => document.getElementById(id);
let monday = new Date();
monday.setDate(monday.getDate() - ((monday.getDay() + 6) % 7));

const card = () => localStorage.getItem('card') ?? '';
const headers = () => (card() ? { 'X-Card': card() } : {});

async function act(row, action) {
  if (action === 'cancel' && row.state === 'booked' && new Date(row.starts_at) - new Date() < 6 * 3600 * 1000) {
    if (!confirm('It is less than 6 hours before the class, so it will still count. Cancel anyway?')) return;
  }
  try {
    const result = await api(`/classes/${row.id}/${action}`, { headers: headers(), body: {} });
    $('message').textContent = result.state === 'waiting' ? `${row.title} is full. You are on the waitlist, and we email you if there is a place.` : '';
  } catch (error) {
    $('message').textContent = error.message;
  }
  await show();
}

function classRow(row) {
  const element = make('article', '', { className: row.state ?? '' });
  const places = row.left > 0 ? `${row.left} places left` : 'Full';
  element.append(make('span', time(row.starts_at)), make('strong', row.title), make('span', `${row.teacher}, ${row.minutes} min`), make('span', places));
  if (card() && new Date(row.starts_at) > new Date()) {
    const label = { booked: 'Cancel', waiting: 'Leave the waitlist' }[row.state] ?? (row.left > 0 ? 'Book' : 'Join the waitlist');
    element.append(make('button', label, { onclick: () => act(row, row.state ? 'cancel' : 'book'), className: row.state ? 'quiet' : '' }));
  }
  return element;
}

async function showMember() {
  $('login').hidden = Boolean(card());
  $('me').hidden = !card();
  if (!card()) return;
  const me = await api('/me', { headers: headers() });
  $('hello').textContent = `Hello ${me.name.split(' ')[0]}`;
  $('passes').replaceChildren(...me.passes.map((pass) => make('li', `${pass.kind}: ${pass.left ?? 'no limit'}${pass.left === null ? '' : ' left'}, until ${niceDay(pass.valid_until)}`)));
  if (!me.passes.length) $('passes').replaceChildren(make('li', 'You have no pass right now. You can buy one at the desk.'));
}

async function show() {
  try {
    await showMember();
  } catch (error) {
    localStorage.removeItem('card');
    $('message').textContent = error.message;
    $('login').hidden = false;
    $('me').hidden = true;
  }
  $('week').textContent = `Week of ${niceDay(iso(monday))}`;
  const days = Map.groupBy(await api(`/timetable?from=${iso(monday)}`, { headers: headers() }), (row) => row.starts_at.slice(0, 10));
  $('days').replaceChildren(...[...days].flatMap(([day, rows]) => [make('h2', niceDay(day)), ...rows.map(classRow)]));
  if (!days.size) $('days').replaceChildren(make('p', 'There are no classes in this week yet.'));
}

function move(days) {
  monday.setDate(monday.getDate() + days);
  return show();
}

$('earlier').onclick = () => move(-7);
$('later').onclick = () => move(7);
$('logout').onclick = () => {
  localStorage.removeItem('card');
  show();
};
$('login').onsubmit = (event) => {
  event.preventDefault();
  localStorage.setItem('card', event.target.card.value.trim());
  $('message').textContent = '';
  show();
};
await show();
