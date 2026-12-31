import { api, euros, fields, make, nice, say } from './api.js';

const path = `member?key=${encodeURIComponent(new URLSearchParams(location.search).get('key') ?? '')}`;
const details = document.querySelector('#details');
const pause = document.querySelector('#pause');

function show(member) {
  document.querySelector('#hello').textContent = `Hello ${member.name}`;
  document.querySelector('#next').textContent = member.ends_on ? `Your membership ended on ${nice(member.ends_on)}.` : `The next box you can change is the one of ${nice(member.next)}.`;
  for (const name of ['size', 'name', 'email', 'phone', 'address', 'door']) details[name].value = member[name];
  details.allergies.value = member.allergies.join(', ');
  document.querySelector('#pauses').replaceChildren(
    ...member.pauses.map(({ first_day: first, last_day: last }) => make('li', { textContent: `${nice(first)} until ${nice(last)}` })));
  document.querySelector('#payments').replaceChildren(
    ...member.payments.map(({ month, amount, status }) => make('li', { textContent: `${month}: ${euros(amount)}${status === 'failed' ? ', did not work' : ''}` })));
}

async function change(body, text) {
  const member = await api(path, body);
  if (!member) return;
  show(member);
  say(text);
}

details.addEventListener('submit', (event) => {
  event.preventDefault();
  change(fields(details), 'Saved');
});
pause.addEventListener('submit', (event) => {
  event.preventDefault();
  change({ action: 'pause', ...fields(pause) }, 'See you after your break');
});
document.querySelector('#leave').addEventListener('click', () => {
  if (confirm('Do you want to stop?')) change({ action: 'leave' }, 'We are sorry to see you go');
});

const member = await api(path);
if (member) show(member);
