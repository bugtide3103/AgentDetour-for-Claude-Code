import assert from 'node:assert/strict';
import test from 'node:test';
import { cartTotal } from '../src/cart.js';
import { format } from '../src/money.js';

const item = (price, extra = {}) => ({ sku: 'test', price, quantity: 1, ...extra });

test('small orders pay full price', () => {
  assert.deepEqual(cartTotal([item(1850)]), { items: 1850, discount: 0, shipping: 695, total: 2545 });
});

test('big orders get 10% off', () => {
  assert.equal(cartTotal([item(12000)]).discount, 1200);
});

test('an order of exactly 100.00 gets the discount', () => {
  assert.equal(cartTotal([item(10000)]).discount, 1000);
});

test('the discount never applies to gift cards', () => {
  assert.equal(cartTotal([item(5000, { giftCard: true, quantity: 4 })]).discount, 0);
});

test('bikes cost more to ship', () => {
  assert.equal(cartTotal([item(9000, { bike: true })]).shipping, 2495);
});

test('shipping is free from 150.00 after the discount', () => {
  assert.equal(cartTotal([item(16000)]).shipping, 695);
  assert.equal(cartTotal([item(17000)]).shipping, 0);
});

test('amounts are shown with two decimals', () => {
  assert.equal(format(695), '€6.95');
});
