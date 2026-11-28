import assert from 'node:assert/strict';
import { test } from 'node:test';
import { addable, asking, lockedLine, picksWith } from './trustChoices.ts';

const rows = [
  { kind: 'reminders', label: 'Reminders', value: 'act' as const, locked: null, can_loosen: true },
  { kind: 'lists', label: 'Lists', value: 'offer' as const, locked: null, can_loosen: true },
  { kind: 'money', label: 'Money', value: 'offer' as const, locked: 'asks' as const, can_loosen: false },
];

test('a save carries every row, with only the changed kind different', () => {
  assert.deepEqual(picksWith(rows, 'reminders', 'offer'), [
    { kind: 'reminders', value: 'offer' },
    { kind: 'lists', value: 'offer' },
    { kind: 'money', value: 'offer' },
  ]);
  assert.deepEqual(picksWith(rows, 'lists', 'act')[1], { kind: 'lists', value: 'act' });
});

test('what asks first and what could are the rows by their value', () => {
  assert.deepEqual(asking(rows).map((r) => r.kind), ['lists', 'money']);
  assert.deepEqual(addable(rows).map((r) => r.kind), ['reminders']);
});

test('a row that asks first says why it cannot be taken off, and one that can be says nothing', () => {
  assert.equal(lockedLine(rows[1]!), null);
  assert.match(lockedLine(rows[2]!)!, /always asks/);
  assert.match(lockedLine({ ...rows[2]!, locked: 'irreversible' })!, /can't be undone/);
  assert.match(lockedLine({ ...rows[1]!, can_loosen: false })!, /admin, or the person who added/);
});
