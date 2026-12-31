import { createHmac, timingSafeEqual } from 'node:crypto';
import { orderLink } from './orders.js';

/** Ask Paylane for a page where the customer can pay. Returns null without a key, as in development. */
export async function startCheckout(order, config) {
  if (!config.pay.key) return null;
  const response = await fetch(`${config.pay.url}/checkouts`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${config.pay.key}`, 'Content-Type': 'application/json' },
    body: JSON.stringify({
      reference: String(order.id),
      amount: order.price,
      currency: 'EUR',
      description: `Portrait of ${order.pet}, ${order.size}`,
      return_url: orderLink(order, config.baseUrl),
    }),
    signal: AbortSignal.timeout(10_000),
  });
  if (!response.ok) throw new Error(`Paylane answered ${response.status}`);
  return (await response.json()).url;
}

export const sign = (body, secret) => createHmac('sha256', secret).update(body).digest('hex');

/** The event in a webhook, or null if Paylane didn't send it. */
export function readWebhook(body, signature, secret) {
  const [expected, given] = [Buffer.from(sign(body, secret)), Buffer.from(signature ?? '')];
  if (!secret || expected.length !== given.length || !timingSafeEqual(expected, given)) return null;
  return JSON.parse(body);
}
