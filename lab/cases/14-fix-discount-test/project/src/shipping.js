const FREE_FROM = 15000;

export function shippingCost(lines, subtotal) {
  if (lines.every((line) => line.giftCard) || subtotal >= FREE_FROM) return 0;
  return lines.some((line) => line.bike) ? 2495 : 695;
}
