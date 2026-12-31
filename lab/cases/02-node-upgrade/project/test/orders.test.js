import assert from 'node:assert/strict';
import test from 'node:test';
import { compose } from '../src/mail.js';
import { customerView, InvalidOrder, move, newOrder, queue, weeksToWait } from '../src/orders.js';
import { CUSTOMER } from './helpers.js';

const paid = (id, day, size = 'large') => ({ id, ...move(newOrder({ ...CUSTOMER, size }), 'waiting', new Date(`2026-03-${day}`)) });

test('the price comes from the size, not from the form', () => {
  assert.equal(newOrder({ ...CUSTOMER, price: 1 }).price, 9500);
});

test('bad orders are refused', () => {
  for (const change of [{ name: ' ' }, { email: 'noor' }, { size: 'huge' }, { size: 'constructor' }, { notes: 'x'.repeat(501) }]) {
    assert.throws(() => newOrder({ ...CUSTOMER, ...change }), InvalidOrder);
  }
});

test('an order goes through every step', () => {
  let order = newOrder(CUSTOMER);
  for (const status of ['waiting', 'painting', 'finished', 'delivered']) order = move(order, status);
  assert.equal(order.history.length, 5);
  assert.throws(() => move(order, 'waiting'), InvalidOrder);
  assert.throws(() => move(newOrder(CUSTOMER), 'finished'), InvalidOrder);
});

test('the queue starts with what is on the easel, then goes by payment', () => {
  const orders = [paid(1, '09'), paid(2, '02'), move(paid(3, '05'), 'painting'), newOrder(CUSTOMER)];
  assert.deepEqual(queue(orders).map((order) => order.id), [3, 2, 1]);
});

test('waiting time depends on the hours of work ahead', () => {
  const orders = ['01', '02', '03', '04', '05'].map((day, i) => paid(i, day));
  assert.equal(weeksToWait(orders[0], orders), 0);
  assert.equal(weeksToWait(orders[4], orders), 2); // 4 x 16 hours
});

test('customers do not get the key or the address back', () => {
  const order = paid(1, '01');
  assert.deepEqual(Object.keys(customerView(order, [order])), ['id', 'pet', 'size', 'price', 'status', 'history', 'weeksToWait']);
});

test('emails use the first name and the private link', () => {
  const order = paid(7, '01');
  const message = compose(order, 'https://pawprint.example');
  assert.equal(message.subject, 'We received your photo of Biscuit');
  assert.match(message.text, /^Hi Noor,/);
  assert.ok(message.text.includes(`https://pawprint.example/order?id=7&key=${order.key}`));
  assert.equal(compose({ ...order, status: 'cancelled' }, ''), null);
});
