import templates from './emails.json' assert { type: 'json' };
import { orderLink } from './orders.js';

/** The email for the current status of an order, or null if that status has none. */
export function compose(order, baseUrl) {
  const template = templates[order.status];
  if (!template) return null;
  const values = { name: order.name.split(' ')[0], pet: order.pet, address: order.address, link: orderLink(order, baseUrl) };
  const fill = (text) => text.replace(/\{(\w+)\}/g, (_, key) => values[key]);
  return { to: order.email, subject: fill(template.subject), text: fill(template.text) };
}

/** Tell the customer about the new status. A failed email is logged and never stops the order. */
export async function notify(order, config, log) {
  const message = compose(order, config.baseUrl);
  if (!message) return false;
  if (!config.mail.url) {
    log.info('email not sent, MAIL_URL is empty', { order: order.id, subject: message.subject });
    return false;
  }
  try {
    const response = await fetch(config.mail.url, {
      method: 'POST',
      headers: { Authorization: `Bearer ${config.mail.key}`, 'Content-Type': 'application/json' },
      body: JSON.stringify({ from: config.mail.from, ...message }),
      signal: AbortSignal.timeout(10_000),
    });
    if (!response.ok) throw new Error(`mail service answered ${response.status}`);
    log.info('email sent', { order: order.id, status: order.status });
    return true;
  } catch (error) {
    log.error('email failed', { order: order.id, error: error.message });
    return false;
  }
}
