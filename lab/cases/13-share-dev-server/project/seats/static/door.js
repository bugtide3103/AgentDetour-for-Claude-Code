const form = document.querySelector('#scan');
const answer = document.querySelector('#answer');
let inside = 0;

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const code = form.code.value;
  form.reset();
  form.code.focus();
  const { welcome, text } = await (await fetch(`/api/door/${form.dataset.show}`, { method: 'POST', body: JSON.stringify({ code }) })).json();
  answer.textContent = text;
  answer.className = welcome ? 'welcome' : 'stop';
  inside += welcome;
  document.querySelector('#count').textContent = `${inside} scanned here`;
});
