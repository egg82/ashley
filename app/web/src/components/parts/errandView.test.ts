import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { ErrandCard, ErrandCheck } from '../../api/types';
import { checkRows, errandRef, footOf, liveCheck, refOf, wallClock } from './errandView.ts';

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

test('an errand ref names its kind and id, and a ref that names no errand is null', () => {
  assert.equal(errandRef('open_errand', 41), 'open_errand:41');
  assert.deepEqual(refOf('open_errand:41'), { kind: 'open_errand', id: 41 });
  assert.deepEqual(refOf('errand:9'), { kind: 'errand', id: 9 });
  for (const bad of ['fact:3', 'errand:', 'errand:x', '41', undefined]) assert.equal(refOf(bad), null, String(bad));
});

test('each run of quiet checks that did nothing folds to one row holding their times', () => {
  const rows = checkRows(open([
    check(1, { judged_quiet: true, at: at(7) }), check(2, { judged_quiet: true, at: at(8) }),
    check(3, { errand_steps: [STEP], told: true, at: at(9) }), check(4, { judged_quiet: true, at: at(10) }),
  ]), NOW);
  assert.deepEqual(rows.map((r) => r.row), ['quiet', 'check', 'quiet']);
  assert.deepEqual(rows[0], { row: 'quiet', times: [at(7), at(8)] });
  assert.deepEqual(rows[2], { row: 'quiet', times: [at(10)] });
});

test('a quiet check that changed something or noted something is not folded away', () => {
  const rows = checkRows(open([check(1, { judged_quiet: true, errand_steps: [STEP] }), check(2, { judged_quiet: true, notes: 'try the hue app' })]), NOW);
  assert.deepEqual(rows.map((r) => r.row), ['check', 'check']);
});

test('checks the prune took read as a row of their own, first, never as nothing', () => {
  const rows = checkRows(open([check(5, { told: true })], { id: 2, earlier_pruned: true }), NOW);
  assert.deepEqual(rows.map((r) => r.row), ['pruned', 'check']);
});

test('the last check still to come is the next one; one already past is a check', () => {
  assert.deepEqual(checkRows(open([check(1, { told: true }), check(2, { at: at(18) })]), NOW).map((r) => r.row), ['check', 'next']);
  assert.deepEqual(checkRows(open([check(1, { told: true }), check(2, { at: at(11) })]), NOW).map((r) => r.row), ['check', 'check']);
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

test('a told errand says where, and one with no place kept says only when', () => {
  const told = (told_in: ErrandCard['told_in']) => footOf({ kind: 'errand', id: 9, state: 'done', told_at: at(11, 30), told_in, errand_checks: [], earlier_pruned: false, for_you: [], errand_steps: [], assumed: [] }, NOW) ?? '';
  assert.match(told({ channel: 'voice', place: 'kitchen', chat_id: null }), /11:30( AM)? by voice in the kitchen$/);
  assert.match(told({ channel: 'discord', place: null, chat_id: null }), /11:30( AM)? on Discord$/);
  assert.match(told({ channel: null, place: null, chat_id: null }), /11:30( AM)?$/);
  assert.match(told(null), /11:30( AM)?$/);
});

test('an errand still going is cancelled at its listed check, and a finished one has nothing to cancel', () => {
  const listed = (state: 'running' | 'done') => [{ kind: 'open_errand' as const, id: 41, errand_id: 38, title: 'Canes', state, lane: 'doing' as const,
    repeats: false, can_tap: false, can_undo: false, at: at(9) }];
  assert.equal(liveCheck('open_errand:38', listed('running')), 41);
  assert.equal(liveCheck('open_errand:38', listed('done')), null);
});

test('a look told after its check says when it was told, not when it looked', () => {
  assert.match(footOf(open([check(1, { told: true, at: at(9) })], { told_at: at(11, 30) }), NOW) ?? '', /11:30/);
});

test('an open-ended errand says when it last told the person something, and that it has not when none was told', () => {
  assert.equal(footOf(open([check(1, { judged_quiet: true })]), NOW), 'Nothing told yet');
  assert.match(footOf(open([check(1, { told: true, at: at(8) }), check(2, { told: true, at: at(9) }), check(3, { at: at(18) })]), NOW) ?? '', /9:00/);
});
