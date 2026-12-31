import { api, iso, make, niceDay, time } from './api.js';

const $ = (id) => document.getElementById(id);
const PASSES = ['try-out', '5 classes', '10 classes', 'monthly'];
let pin = sessionStorage.getItem('pin') ?? prompt('PIN of the front desk') ?? '';

async function desk(path, body) {
  try {
    const result = await api(`/desk${path}`, { headers: { 'X-Pin': pin }, body });
    sessionStorage.setItem('pin', pin);
    $('message').textContent = '';
    return result;
  } catch (error) {
    if (error.message === 'Wrong PIN') sessionStorage.removeItem('pin');
    $('message').textContent = error.message;
    throw error;
  }
}

async function showPeople(row) {
  const people = await desk(`/classes/${row.id}`);
  $('people').replaceChildren(make('h3', `${time(row.starts_at)} ${row.title}, ${people.length} of ${row.places}`), ...people.map((person) => {
    const item = make('li', '', { className: person.checked_in_at ? 'here' : '' });
    const button = make('button', person.checked_in_at ? 'Not here after all' : 'Here', { onclick: async () => {
      await desk(`/bookings/${person.id}`, {});
      await showPeople(row);
    } });
    item.append(make('span', person.name), make('small', person.from_waitlist ? 'came from the waitlist' : person.notes), button);
    return item;
  }));
}

function memberCard(member) {
  const element = make('article');
  const passes = member.passes.map((pass) => `${pass.kind}${pass.left === null ? '' : `, ${pass.left} left`}, until ${niceDay(pass.valid_until)}`);
  element.append(make('strong', member.name), make('span', `${member.email}, card ${member.card}`), make('span', passes.join('; ') || 'No pass'));
  const select = make('select');
  select.append(...PASSES.map((kind) => new Option(kind)));
  const sell = make('button', 'Sell', { onclick: async () => {
    await desk(`/members/${member.id}/passes`, { kind: select.value });
    await search();
  } });
  const card = make('button', 'New card', { className: 'quiet', onclick: async () => {
    if (confirm(`The old card of ${member.name} stops working. Go on?`)) await desk(`/members/${member.id}/card`, {});
    await search();
  } });
  element.append(select, sell, card);
  return element;
}

async function search() {
  const members = await desk(`/members?q=${encodeURIComponent($('search').q.value)}`);
  $('members').replaceChildren(...members.map(memberCard));
}

$('search').onsubmit = (event) => {
  event.preventDefault();
  search();
};
$('add').onsubmit = async (event) => {
  event.preventDefault();
  const member = Object.fromEntries(new FormData(event.target));
  await desk('/members', member);
  event.target.reset();
  $('search').q.value = member.email;
  await search();
};

const today = iso(new Date());
const classes = (await api(`/timetable?from=${today}`)).filter((row) => row.starts_at.startsWith(today));
$('classes').append(...classes.map((row) => make('button', `${time(row.starts_at)} ${row.title}`, { onclick: () => showPeople(row) })));
if (!classes.length) $('classes').textContent = 'No classes today';
