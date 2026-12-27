import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { Line } from './overlay.ts';
import { failedLine, missedFor, overlaid } from './overlay.ts';

const at = '2026-11-08T12:00:00Z';
const asked = (working?: boolean): Line => ({ key: 't1', author: 'person', text: 'plan thanksgiving', at, turn: 1, working });
const answer: Line = { key: 't2', author: 'ashley', text: 'Here is the plan.', at, turn: 2 };

test('each reason a turn has no reply marks the line owed an answer with its own status', () => {
  assert.equal(missedFor('unavailable'), 'unreachable');
  assert.equal(missedFor('refused'), 'refused');
  assert.equal(missedFor('retrying'), 'retrying');
  assert.equal(missedFor('unfinished'), 'unfinished');
  assert.equal(missedFor('too_big'), 'too_big');
});

test('a reason for no reply shows once the work is gone, one kept to try again while it is in flight too, and a later reply replaces it', () => {
  for (const [before, why, now, marks] of [
    [[asked(false)], 'too_big', [asked(false)], ['too_big']],
    [[asked(false)], 'unfinished', [asked(false)], ['unfinished']],
    [[asked(true)], 'retrying', [asked(true)], ['retrying']],
    [[asked(true)], 'retrying', [asked(false), answer], [undefined, undefined]],
  ] as const) {
    assert.deepEqual(overlaid(now, { failed: failedLine(before, why), mine: null, hers: null }).map((l) => l.missed), marks, why);
  }
  assert.equal(failedLine([asked(false), answer], 'retrying'), null);
});
