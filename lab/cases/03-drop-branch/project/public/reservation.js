import { niceDay } from './hours.js';

const query = new URLSearchParams(location.search);
const url = `/api/reservations/${Number(query.get('id'))}`;
const key = `?key=${encodeURIComponent(query.get('key') ?? '')}`;
const status = document.querySelector('#status');
const cancel = document.querySelector('#cancel');

const TEXTS = {
  new: (day) => `Thank you! We'll email you when your plants are ready. You said you would come on ${day}.`,
  ready: () => 'Your plants are ready, on the shelf next to the till.',
  collected: () => 'You collected these plants. We hope they like it at your place!',
  cancelled: () => 'This reservation was cancelled.',
};

async function show(response) {
  const reservation = await response.json();
  if (!response.ok) {
    status.textContent = `${reservation.error}. Please use the whole link from the email.`;
    return;
  }
  status.textContent = TEXTS[reservation.status](niceDay(reservation.day));
  cancel.hidden = !reservation.canCancel;
  document.querySelector('#items').replaceChildren(
    ...reservation.items.map((item) => Object.assign(document.createElement('li'), { textContent: `${item.count} x ${item.name}` })),
  );
}

cancel.addEventListener('click', async () => {
  if (confirm('Cancel this reservation?')) await show(await fetch(`${url}/cancel${key}`, { method: 'POST' }));
});
await show(await fetch(url + key));
