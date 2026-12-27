import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { Line } from './overlay.ts';
import { overlaid } from './overlay.ts';
import { endsOnHeldLine, stalledLine } from './stalled.ts';

const at = '2026-10-31T12:00:00Z';
const asked = (working?: boolean): Line => ({ key: 't1', author: 'person', text: 'is it raining', at, turn: 1, working });
const held: Line = { key: 't2', author: 'ashley', text: 'Let me check.', at, turn: 2, follows: true };
const answer: Line = { key: 't3', author: 'ashley', text: 'No rain today.', at, turn: 3 };
const none = { failed: null, mine: null, hers: null };

test('a conversation has stalled only when it ends on her held line with no work in flight for the line it owes', () => {
  for (const [lines, stalled] of [
    [[asked(false), held], true], [[asked(), held], true], [[asked(false), held, held], true],
    [[asked(true), held, answer, asked(false), held], true],
    [[asked(true), held], false], [[asked(true), held, held], false], [[asked(false), held, answer], false],
    [[asked(false), held, asked(false)], false], [[asked(false)], false], [[held], false], [[], false],
  ] as const) assert.equal(endsOnHeldLine(lines), stalled, JSON.stringify(lines));
});

test('a stalled turn marks the line owed an answer, and an answer that lands later clears it', () => {
  const lines = [asked(false), held];
  const marked = stalledLine(lines);
  assert.equal(marked?.missed, 'stalled');
  assert.equal(overlaid(lines, { ...none, failed: marked })[0]!.missed, 'stalled');
  assert.deepEqual(overlaid([...lines, answer], { ...none, failed: marked }).map((l) => l.missed), [undefined, undefined, undefined]);
});
