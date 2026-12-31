// The basket is only kept in the browser, until somebody reserves it
const KEY = 'fernway-basket';

export function read() {
  try {
    return JSON.parse(localStorage.getItem(KEY)) ?? {};
  } catch {
    return {};
  }
}

export function set(slug, count) {
  const basket = { ...read(), [slug]: count };
  if (!count) delete basket[slug];
  localStorage.setItem(KEY, JSON.stringify(basket));
  showCount();
}

export function empty() {
  localStorage.removeItem(KEY);
  showCount();
}

function showCount() {
  const count = Object.values(read()).reduce((sum, number) => sum + number, 0);
  document.querySelector('#basket-count').textContent = count ? `(${count})` : '';
}

for (const button of document.querySelectorAll('[data-add]')) {
  button.addEventListener('click', () => {
    set(button.dataset.add, (read()[button.dataset.add] ?? 0) + 1);
    button.textContent = 'Added. Put another one in?';
  });
}
showCount();
