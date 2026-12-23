import assert from 'node:assert/strict';
import { test } from 'node:test';
import { whereOf } from './jobWhere.ts';

test('a job made before the hand-off was kept shows no rows', () => {
  assert.equal(whereOf({}), null);
});

test('a placed job shows its machine, the rule, her line and her estimate', () => {
  assert.deepEqual(whereOf({ machine: 'workstation', placed_by: 'free_fit', why: 'The solver is there', estimate_minutes: 40 }),
    { where: 'workstation', rule: 'Free, and has what it needs', why: 'The solver is there', time: 'About 40 min, by her estimate' });
});

test('her sandbox is named as the place, and an estimate left out is not a number', () => {
  assert.deepEqual(whereOf({ machine: null, placed_by: 'sandbox', why: null, estimate_minutes: null }),
    { where: 'Her own sandbox', rule: null, why: null, time: 'No estimate' });
});
