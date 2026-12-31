import { randomBytes, timingSafeEqual } from 'node:crypto';
import { sizeOf } from './sizes.js';

const NEXT = {
  unpaid: ['waiting', 'cancelled'],
  waiting: ['painting', 'cancelled'],
  painting: ['finished'],
  finished: ['delivered'],
  delivered: [],
  cancelled: [],
};
const LIMITS = { name: 80, email: 120, address: 300, pet: 40, notes: 500 };
const HOURS_PER_WEEK = 50; // Marta and Ines together

export class InvalidOrder extends Error {}

/** A new, unpaid order from what the customer typed. */
export function newOrder(form, now = new Date()) {
  const order = {};
  for (const [field, limit] of Object.entries(LIMITS)) {
    order[field] = String(form[field] ?? '').trim();
    if (!order[field] && field !== 'notes') throw new InvalidOrder(`Please fill in: ${field}`);
    if (order[field].length > limit) throw new InvalidOrder(`This is too long: ${field}`);
  }
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(order.email)) throw new InvalidOrder('That email address looks wrong');
  try {
    order.price = sizeOf(form.size).price;
  } catch {
    throw new InvalidOrder('Please pick a size');
  }
  return {
    ...order,
    size: form.size,
    photo: null,
    key: randomBytes(12).toString('hex'),
    status: 'unpaid',
    history: [{ status: 'unpaid', at: now.toISOString() }],
  };
}

export function move(order, status, now = new Date()) {
  if (!NEXT[order.status].includes(status)) throw new InvalidOrder(`Order ${order.id} can't go from ${order.status} to ${status}`);
  return { ...order, status, history: [...order.history, { status, at: now.toISOString() }] };
}

export const nextSteps = (order) => NEXT[order.status];
export const reached = (order, status) => order.history.find((step) => step.status === status)?.at;
export const orderLink = (order, baseUrl) => `${baseUrl}/order?id=${order.id}&key=${order.key}`;

export function keyMatches(order, key) {
  const [expected, given] = [Buffer.from(order.key), Buffer.from(key ?? '')];
  return expected.length === given.length && timingSafeEqual(expected, given);
}

/** Orders that still need work: first what is on the easel, then by date of payment. */
export function queue(orders) {
  const rank = { finished: 0, painting: 1, waiting: 2 };
  return orders
    .filter((order) => order.status in rank)
    .sort((a, b) => rank[a.status] - rank[b.status] || reached(a, 'waiting').localeCompare(reached(b, 'waiting')));
}

/** How many weeks until we start on this order. */
export function weeksToWait(order, orders) {
  const ahead = queue(orders).filter((other) => other.status === 'waiting');
  const position = ahead.findIndex((other) => other.id === order.id);
  if (position < 0) return 0;
  const hours = ahead.slice(0, position).reduce((sum, other) => sum + sizeOf(other.size).hours, 0);
  return Math.ceil(hours / HOURS_PER_WEEK);
}

/** What a customer may see of their own order. */
export function customerView(order, orders) {
  const { id, pet, size, price, status, history } = order;
  return { id, pet, size, price, status, history, weeksToWait: weeksToWait(order, orders) };
}
