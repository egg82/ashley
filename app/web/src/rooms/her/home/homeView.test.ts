import assert from 'node:assert/strict';
import { test } from 'node:test';
import { houseLine, laneCounts } from './homeView.ts';

test('an unreadable board is unknown, not zero', () => {
  assert.deepEqual(laneCounts([], false), { waiting: null, doing: null });
});

test('the house line says how many need the person, all clear only when every part was read, and what was not read', () => {
  assert.deepEqual(houseLine(1, []), { said: '1 needs you', unread: null });
  assert.deepEqual(houseLine(3, []), { said: '3 need you', unread: null });
  assert.deepEqual(houseLine(0, []), { said: 'all clear', unread: null });
  assert.deepEqual(houseLine(0, ['The house', 'Printers']), { said: null, unread: "couldn't read the house, printers" });
  assert.deepEqual(houseLine(2, ['Printers']), { said: '2 need you', unread: "couldn't read printers" });
});
