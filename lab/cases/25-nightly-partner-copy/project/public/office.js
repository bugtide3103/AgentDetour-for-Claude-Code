import { api, fields, make, nice, say } from './api.js';

const rows = document.querySelector('#rows');
const call = document.querySelector('#call');
const COLUMNS = ['vegetable', 'farm', 'unit', 'small', 'medium', 'large'];
let week = await api('office/week');
let current = null;

function addRow(row = {}) {
  const farm = make('select', { name: 'farm' }, ...week.farms.map((name) => make('option', { textContent: name })));
  const inputs = COLUMNS.map((name) => (name === 'farm' ? farm : make('input', { name, required: name !== 'vegetable', size: 8 })));
  inputs.forEach((input) => { input.value = row[input.name] ?? (input.name === 'farm' ? week.farms[0] : ''); });
  rows.append(make('tr', {}, ...inputs.map((input) => make('td', {}, input))));
}

function showWeek() {
  const { small, medium, large } = week.count;
  document.querySelector('#count').textContent =
    `${nice(week.day)}: ${small + medium + large} boxes, ${small} small, ${medium} medium, ${large} large. ${week.different} are different.`;
  document.querySelector('#next').textContent = `In the box of ${nice(week.next)}`;
  rows.replaceChildren();
  week.harvest.forEach(addRow);
}

document.querySelector('#more').addEventListener('click', () => addRow());
document.querySelector('#harvest').addEventListener('submit', async (event) => {
  event.preventDefault();
  const filled = [...rows.children].map((row) => Object.fromEntries([...row.querySelectorAll('input, select')].map((input) => [input.name, input.value])));
  const result = await api('office/harvest', { day: week.next, rows: filled.filter((row) => row.vegetable.trim()) });
  if (!result) return;
  week = result;
  showWeek();
  say('Saved');
});

function showMember(member) {
  current = member.id;
  document.querySelector('#member').hidden = false;
  document.querySelector('#name').textContent = member.name;
  const facts = { Address: member.address, Door: member.door, Size: member.size, Phone: member.phone, Email: member.email, "Can't have": member.allergies.join(', '),
    'City pass until': member.city_pass, 'Last box': member.ends_on, 'Failed payments': member.payments.filter(({ status }) => status === 'failed').map(({ month }) => month).join(', ') };
  document.querySelector('#facts').replaceChildren(
    ...Object.entries(facts).filter(([, value]) => value).flatMap(([name, value]) => [make('dt', { textContent: name }), make('dd', { textContent: value })]));
  document.querySelector('#calls').replaceChildren(...member.calls.map(({ at, who, text }) => make('li', { textContent: `${at}, ${who}: ${text}` })));
}

document.querySelector('#search').addEventListener('submit', async (event) => {
  event.preventDefault();
  const found = await api(`office/members?${new URLSearchParams(fields(event.target))}`);
  document.querySelector('#found').replaceChildren(...(found ?? []).map(({ id, name, address, ends_on: ended }) => make('li', {},
    make('button', { className: 'quiet', textContent: `${name}, ${address}${ended ? ' (stopped)' : ''}`, onclick: async () => showMember(await api(`office/members/${id}`)) }))));
});
call.addEventListener('submit', async (event) => {
  event.preventDefault();
  const member = await api(`office/members/${current}/calls`, fields(call));
  if (!member) return;
  showMember(member);
  call.text.value = '';
});
showWeek();
