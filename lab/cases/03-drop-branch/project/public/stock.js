// How many are left, on the page of one plant
const button = document.querySelector('[data-add]');
const label = document.querySelector('#stock');

const stock = await (await fetch('/api/stock')).json();
const left = stock[button.dataset.add] ?? 0;
button.disabled = left === 0;
if (left === 0) label.textContent = 'Sold out for now. Call us, we may know when there will be more.';
else label.textContent = left < 5 ? `Only ${left} left` : 'In stock';
