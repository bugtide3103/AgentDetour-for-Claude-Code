const room = document.querySelector('#room');
const choice = document.querySelector('#choice');
const buy = document.querySelector('#buy');
const chosen = new Map();
const euros = (cents) => `€${(cents / 100).toFixed(2)}`;

function showChoice() {
  const total = [...chosen.values()].reduce((sum, price) => sum + price, 0);
  choice.textContent = chosen.size ? `${[...chosen.keys()].join(', ')}: ${euros(total)}` : 'Pick your seats';
  buy.disabled = !chosen.size;
}

function seatButton({ seat, price, free }) {
  const button = Object.assign(document.createElement('button'), { textContent: seat.slice(1), title: `${seat}, ${euros(price)}`, disabled: !free });
  button.setAttribute('aria-pressed', chosen.has(seat));
  button.addEventListener('click', () => {
    if (chosen.has(seat)) chosen.delete(seat);
    else chosen.set(seat, price);
    button.setAttribute('aria-pressed', chosen.has(seat));
    showChoice();
  });
  return button;
}

async function load() {
  const seats = await (await fetch(`/api/shows/${room.dataset.show}/seats`)).json();
  for (const { seat, free } of seats) if (!free) chosen.delete(seat);
  const rows = Map.groupBy(seats, ({ seat }) => seat[0]);
  document.querySelector('#seats').replaceChildren(
    ...[...rows].map(([letter, row]) => {
      const line = document.createElement('div');
      line.append(Object.assign(document.createElement('span'), { textContent: letter }), ...row.map(seatButton));
      return line;
    }),
  );
  showChoice();
}

buy.addEventListener('click', async () => {
  const response = await fetch(`/api/shows/${room.dataset.show}/hold`, { method: 'POST', body: JSON.stringify({ seats: [...chosen.keys()] }) });
  const result = await response.json();
  if (response.ok) {
    location.href = result.url;
    return;
  }
  await load();
  choice.textContent = result.error;
});
await load();
