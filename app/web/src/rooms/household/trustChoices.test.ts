import assert from 'node:assert/strict';
import { test } from 'node:test';
import { addable, asking, lockedLine, picksWith, rowState } from './trustChoices.ts';

const rows = [
  { kind: 'reminders', label: 'Reminders', value: 'act' as const, locked: null, can_loosen: true, shipped: 'act' as const },
  { kind: 'lists', label: 'Lists', value: 'offer' as const, locked: null, can_loosen: true, shipped: 'act' as const },
  { kind: 'money', label: 'Money', value: 'offer' as const, locked: 'asks' as const, can_loosen: false, shipped: 'offer' as const },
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

test('a row is locked with its reason, set by you when it differs from how it shipped, and as shipped otherwise', () => {
  assert.deepEqual(rowState(rows[0]!), { value: 'act', locked: null, source: 'as shipped' });
  assert.deepEqual(rowState(rows[1]!), { value: 'offer', locked: null, source: 'you set this' });
  const money = rowState(rows[2]!);
  assert.equal(money.source, null);
  assert.match(money.locked!, /always asks/);
});

test('a kind that ships asking first is as shipped while it asks, and set by you once it just does it', () => {
  const mail = { kind: 'messages', label: 'Send email', value: 'offer' as const, locked: null, can_loosen: true, shipped: 'offer' as const };
  assert.equal(rowState(mail).source, 'as shipped');
  assert.equal(rowState({ ...mail, value: 'act' }).source, 'you set this');
});
