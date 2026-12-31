const STEPS = { waiting: 'Paid, in the queue', painting: 'On the easel', finished: 'Finished, drying', delivered: 'On the way to you' };
const show = (id, text) => (document.querySelector(id).textContent = text);

function message(order) {
  if (order.status === 'unpaid') return 'We are waiting for your payment. This can take a few minutes.';
  if (order.status === 'cancelled') return 'This order was cancelled.';
  if (order.status !== 'waiting') return '';
  return order.weeksToWait ? `We expect to start in about ${order.weeksToWait} weeks.` : 'You are next!';
}

const response = await fetch(`/api/orders/${new URLSearchParams(location.search).get('id')}${location.search}`);
if (response.ok) {
  const order = await response.json();
  show('#title', `The portrait of ${order.pet}`);
  show('#message', message(order));
  for (const [status, label] of Object.entries(STEPS)) {
    const step = order.history.find((entry) => entry.status === status);
    const item = document.createElement('li');
    item.className = step ? 'done' : '';
    item.textContent = step ? `${label}, ${new Date(step.at).toLocaleDateString()}` : label;
    document.querySelector('#steps').append(item);
  }
} else {
  show('#title', "We can't find that order");
  show('#message', 'Please use the whole link from the email.');
}
