import { sum } from './money.js';
import { shippingCost } from './shipping.js';

const DISCOUNT_FROM = 10000;
const DISCOUNT_RATE = 0.1;

const lineTotal = (line) => line.price * line.quantity;

export function cartTotal(lines) {
  const items = sum(lines.map(lineTotal));
  const eligible = sum(lines.filter((line) => !line.giftCard).map(lineTotal));
  const discount = eligible > DISCOUNT_FROM ? Math.floor(eligible * DISCOUNT_RATE) : 0;
  const shipping = shippingCost(lines, items - discount);
  return { items, discount, shipping, total: items - discount + shipping };
}
