import assert from 'node:assert/strict';
import { test } from 'node:test';
import { choicesOn } from './choicesView.ts';
import type { Line } from './overlay.ts';

const at = '2026-11-29T12:00:00Z';
const asks: Line = { key: 't2', author: 'ashley', text: 'Tue 4:30 or Thu 9:00?', at, turn: 2, choices: ['Tue 4:30', 'Thu 9:00'] };

test('once a later line exists, or while she is thinking, her line offers none', () => {
  assert.deepEqual(choicesOn(asks, true, false), []);
  assert.deepEqual(choicesOn(asks, false, true), []);
});
