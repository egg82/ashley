import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { Line } from './overlay.ts';
import { stalledLine } from './stalled.ts';

const at = '2026-10-31T12:00:00Z';
const person = (n: number, working?: boolean): Line => ({ key: `p${n}`, author: 'person', text: `ask ${n}`, at, turn: n, working });
const held = (n: number): Line => ({ key: `h${n}`, author: 'ashley', text: 'Let me check.', at, turn: n, follows: true });
const said = (n: number): Line => ({ key: `a${n}`, author: 'ashley', text: 'Done.', at, turn: n });

test('the marked line is the person line owed an answer, otherwise unchanged', () => {
  const owed = person(4, false);
  const marked = stalledLine([person(1, false), held(2), said(3), owed, held(5)]);
  assert.deepEqual(marked, { ...owed, missed: 'stalled' });
});
