const LABELS = { waiting: 'Mark as paid', painting: 'Start painting', finished: 'Finished', delivered: 'Sent', cancelled: 'Cancel' };
const list = document.querySelector('#orders');
const all = document.querySelector('#all');

async function api(path, options) {
  const response = await fetch(`/api/studio/orders${path}`, options);
  const result = await response.json();
  if (!response.ok) throw new Error(result.error);
  return result;
}

function card(order) {
  const element = document.querySelector('#card').content.cloneNode(true);
  const find = (selector) => element.querySelector(selector);
  const paid = order.history.find((step) => step.status === 'waiting');
  find('article').dataset.status = order.status;
  find('h2').textContent = `${order.id} ${order.pet}`;
  find('.details').textContent = `${order.status}, ${order.size}, ${order.name}${paid ? `, paid ${new Date(paid.at).toLocaleDateString()}` : ''}`;
  find('.notes').textContent = order.notes;
  if (order.photo) {
    find('.photo').href = find('img').src = `/api/studio/orders/${order.id}/photo`;
  } else {
    find('.photo').remove();
  }
  for (const status of order.next) {
    const button = document.createElement('button');
    button.textContent = LABELS[status];
    button.addEventListener('click', async () => {
      if (!confirm(`${order.pet}: ${LABELS[status].toLowerCase()}? The customer may get an email.`)) return;
      await api(`/${order.id}/status`, { method: 'POST', body: JSON.stringify({ status }) }).catch((error) => alert(error.message));
      await refresh();
    });
    find('.actions').append(button);
  }
  return element;
}

async function refresh() {
  const orders = await api(all.checked ? '?all=1' : '');
  document.querySelector('#count').textContent = `${orders.length} orders`;
  list.replaceChildren(...orders.map(card));
}

all.addEventListener('change', refresh);
await refresh();
