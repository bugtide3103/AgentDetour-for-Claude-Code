const form = document.querySelector('#filters');
const cards = [...document.querySelectorAll('.plant')];

const has = (list, value) => !value || list.split(' ').includes(value);

function matches({ dataset }, { search, category, light, month, evergreen }) {
  return (
    search.toLowerCase().split(/\s+/).every((word) => dataset.words.includes(word)) &&
    (!category || dataset.category === category) &&
    has(dataset.light, light) &&
    has(dataset.months, month) &&
    (!evergreen || dataset.evergreen === 'true')
  );
}

function filter() {
  const wanted = Object.fromEntries(new FormData(form));
  for (const card of cards) card.hidden = !matches(card, wanted);
  const count = cards.filter((card) => !card.hidden).length;
  document.querySelector('#count').textContent = count === 1 ? '1 plant' : `${count || 'No'} plants`;
  // Keep the filters in the address, so a search can be shared
  const query = new URLSearchParams(Object.entries(wanted).filter(([, value]) => value));
  history.replaceState(null, '', query.size ? `?${query}` : location.pathname);
}

for (const [name, value] of new URLSearchParams(location.search)) {
  const field = form.elements[name];
  if (field?.type === 'checkbox') field.checked = value === 'true';
  else if (field) field.value = value;
}
form.addEventListener('input', filter);
form.addEventListener('submit', (event) => event.preventDefault());
filter();
