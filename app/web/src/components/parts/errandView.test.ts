import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { ErrandCard, ErrandCheck } from '../../api/types';
import { checkRows, footOf, liveCheck, wallClock } from './errandView.ts';

const NOW = new Date(2026, 10, 27, 12, 0);
const at = (h: number, m = 0, day = 27) => new Date(2026, 10, day, h, m).toISOString();

function check(id: number, over: Partial<ErrandCheck> = {}): ErrandCheck {
  return { id, at: at(7), notes: null, judged_quiet: false, told: false, errand_steps: [], brought_up: [], ...over };
}

function open(checks: ErrandCheck[], over: Partial<ErrandCard> = {}): ErrandCard {
  return { kind: 'open_errand', id: checks[0]?.id ?? 1, asked_words: 'see what you can do', understood: 'Help her wake up',
    until_local: '2026-11-28T17:00', errand_checks: checks, earlier_pruned: false, for_you: [], errand_steps: [], assumed: [], ...over };
}

const STEP = { id: 70, summary: 'Set the bedroom lights to come up at 6:40', at: at(7, 1), can_undo: true };

test('a quiet check that changed something or noted something is not folded away', () => {
  const rows = checkRows(open([check(1, { judged_quiet: true, errand_steps: [STEP] }), check(2, { judged_quiet: true, notes: 'try the hue app' })]), NOW);
  assert.deepEqual(rows.map((r) => r.row), ['check', 'check']);
});

test('checks the prune took read as a row of their own, first, never as nothing', () => {
  const rows = checkRows(open([check(5, { told: true })], { id: 2, earlier_pruned: true }), NOW);
  assert.deepEqual(rows.map((r) => r.row), ['pruned', 'check']);
});

test('the household wall clock is shown as written', () => {
  assert.match(wallClock('2026-11-28T17:00', NOW), /Nov 28.*17:00|Nov 28.*5:00/);
});

test('a one-shot errand says where it stands, and once done whether it was told', () => {
  const once = (over: Partial<ErrandCard>): ErrandCard => ({ kind: 'errand', id: 9, errand_checks: [], earlier_pruned: false, for_you: [], errand_steps: [], assumed: [], ...over });
  assert.equal(footOf(once({ state: 'due' }), NOW), 'Not started yet');
  assert.equal(footOf(once({ state: 'given_up' }), NOW), "She couldn't finish it");
  assert.equal(footOf(once({ state: 'done' }), NOW), 'Done · not told yet');
  assert.match(footOf(once({ state: 'done', told_at: at(11, 30) }), NOW) ?? '', /^Done · told you .*11:30/);
  assert.equal(footOf(once({ state: null }), NOW), null);
});

test('an errand still going is cancelled at its listed check, and a finished one has nothing to cancel', () => {
  const listed = (state: 'running' | 'done') => [{ kind: 'open_errand' as const, id: 41, errand_id: 38, title: 'Canes', state, lane: 'doing' as const,
    repeats: false, can_tap: false, can_undo: false, at: at(9) }];
  assert.equal(liveCheck('open_errand:38', listed('running')), 41);
  assert.equal(liveCheck('open_errand:38', listed('done')), null);
});
