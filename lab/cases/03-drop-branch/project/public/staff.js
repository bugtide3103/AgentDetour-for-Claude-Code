import { niceDay } from './hours.js';

const LABELS = { ready: 'Ready to collect', collected: 'Collected and paid', cancelled: 'Cancel' };
const list = document.querySelector('#reservations');
const all = document.querySelector('#all');
const add = (parent, tag, text = '', properties = {}) => {
  const element = Object.assign(document.createElement(tag), { textContent: text, ...properties });
  parent.append(element);
  return element;
};

async function change(reservation, status) {
  if (status === 'cancelled' && !confirm(`Cancel the reservation of ${reservation.name}? They get an email.`)) return;
  const response = await fetch(`/api/staff/reservations/${reservation.id}`, { method: 'POST', body: JSON.stringify({ status }) });
  if (!response.ok) alert((await response.json()).error);
  await show();
}

function card(reservation) {
  const element = document.createElement('article');
  element.className = `reservation ${reservation.status}`;
  add(element, 'h3', `${reservation.id} ${reservation.name}`);
  add(element, 'p', [reservation.status, reservation.phone, `£${(reservation.total / 100).toFixed(2)}`].filter(Boolean).join(', '));
  const items = add(element, 'ul');
  for (const item of reservation.items) add(items, 'li', `${item.count} x ${item.name}`);
  if (reservation.notes) add(element, 'p', `"${reservation.notes}"`);
  for (const status of reservation.next) add(element, 'button', LABELS[status], { onclick: () => change(reservation, status) });
  return element;
}

async function show() {
  const reservations = (await (await fetch('/api/staff/reservations')).json()).filter((reservation) => all.checked || reservation.next.length);
  list.replaceChildren();
  for (const [day, group] of Map.groupBy(reservations, (reservation) => reservation.day)) {
    add(list, 'h2', niceDay(day));
    const cards = add(list, 'div', '', { className: 'cards' });
    cards.append(...group.map(card));
  }
  if (!reservations.length) add(list, 'p', 'Nothing to pick today.');
}

all.addEventListener('change', show);
await show();
