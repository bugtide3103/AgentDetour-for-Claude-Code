import assert from 'node:assert/strict';
import test from 'node:test';
import { conflicts, hours, hoursByPerson } from '../src/shifts.js';

const morning = { who: 'Ines', where: 'Harbour', start: '2026-11-02T07:00', end: '2026-11-02T15:00' };
const late = { who: 'Ines', where: 'Station', start: '2026-11-02T14:00', end: '2026-11-02T18:00' };

test('hours', () => {
  assert.equal(hours(morning), 8);
  assert.deepEqual(hoursByPerson([morning, late]), { Ines: 12 });
});

test('one person can not be in two places', () => {
  assert.equal(conflicts([morning, late]).length, 1);
  assert.equal(conflicts([morning, { ...late, who: 'Tariq' }]).length, 0);
});
