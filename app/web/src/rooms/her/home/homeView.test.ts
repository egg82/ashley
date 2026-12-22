import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { WorkItem } from '../../../api/types';
import { greeting, houseLine, laneCounts } from './homeView.ts';

const item = (lane: string) => ({ lane }) as unknown as WorkItem;

test('the greeting follows the hour and uses the first name', () => {
  assert.equal(greeting(8, 'Sam Reed'), 'Good morning, Sam');
  assert.equal(greeting(12, 'Sam Reed'), 'Good afternoon, Sam');
  assert.equal(greeting(18, 'Sam'), 'Good evening, Sam');
});

test('the greeting drops the name when there is none', () => {
  assert.equal(greeting(9, '  '), 'Good morning');
});

test('lane counts come from the board', () => {
  assert.deepEqual(laneCounts([item('waiting'), item('doing'), item('waiting'), item('on_her_own')], true), { waiting: 2, doing: 1 });
});

test('an unreadable board is unknown, not zero', () => {
  assert.deepEqual(laneCounts([], false), { waiting: null, doing: null });
});

test('a readable empty board is zero', () => {
  assert.deepEqual(laneCounts([], true), { waiting: 0, doing: 0 });
});

test('the house line says how many need the person, all clear only when every part was read, and what was not read', () => {
  assert.deepEqual(houseLine(1, []), { said: '1 needs you', unread: null });
  assert.deepEqual(houseLine(3, []), { said: '3 need you', unread: null });
  assert.deepEqual(houseLine(0, []), { said: 'all clear', unread: null });
  assert.deepEqual(houseLine(0, ['The house', 'Printers']), { said: null, unread: "couldn't read the house, printers" });
  assert.deepEqual(houseLine(2, ['Printers']), { said: '2 need you', unread: "couldn't read printers" });
});
