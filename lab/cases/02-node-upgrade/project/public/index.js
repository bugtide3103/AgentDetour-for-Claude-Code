const form = document.querySelector('#order');
const problem = document.querySelector('#problem');
const preview = document.querySelector('#preview');

const sizes = await (await fetch('/api/sizes')).json();
for (const [name, { label, cm, price }] of Object.entries(sizes)) {
  const option = document.createElement('label');
  const radio = Object.assign(document.createElement('input'), { type: 'radio', name: 'size', value: name, checked: name === 'medium' });
  option.append(radio, ` ${label}, ${cm.join(' × ')} cm, €${price / 100}`);
  document.querySelector('#sizes').append(option);
}

form.photo.addEventListener('change', () => {
  const [file] = form.photo.files;
  URL.revokeObjectURL(preview.src);
  preview.hidden = !file;
  if (file) preview.src = URL.createObjectURL(file);
});

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const button = form.querySelector('button');
  button.disabled = true;
  problem.textContent = '';
  try {
    const response = await fetch('/api/orders', { method: 'POST', body: new FormData(form) });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error);
    location.href = result.payUrl ?? `/order?id=${result.id}&key=${result.key}`;
  } catch (error) {
    problem.textContent = error.message;
    button.disabled = false;
  }
});
