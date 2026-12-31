import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { isOpen, openDays } from '../public/hours.js';

const hours = JSON.parse(readFileSync('data/hours.json', 'utf8'));

test('summer and winter hours', () => {
  assert.ok(isOpen(hours, new Date(2026, 5, 10, 9, 0)));
  assert.ok(!isOpen(hours, new Date(2026, 5, 10, 17, 30)));
  assert.ok(!isOpen(hours, new Date(2026, 0, 14, 9, 30)));
  assert.ok(isOpen(hours, new Date(2026, 0, 14, 10, 0)));
});

test('closed on Mondays and holidays', () => {
  assert.ok(!isOpen(hours, new Date(2026, 5, 8, 12, 0)));
  assert.ok(!isOpen(hours, new Date(2026, 11, 25, 12, 0)));
});

test('the next open days skip Christmas and Mondays', () => {
  assert.deepEqual(openDays(hours, new Date(2026, 11, 23, 15), 3), ['2026-12-27', '2026-12-29', '2026-12-30']);
});
