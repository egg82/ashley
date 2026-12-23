import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { PieceRun, PieceSimulation } from '../../../api/types.ts';
import { anySolved, motionText, motionVerdictOf, noResultText, studyText, verdictOf, type Motion, type Study } from './simFacts.ts';

const solved: Study = {
  part: 'bracket', material: 'PETG', safety_factor_low: 1.78, safety_factor_high: 2.136, min_safety_factor: 2,
  peak_von_mises_mpa: 14.044, max_deflection_mm: 3.43371, stress_view: 'stress_bracket.glb',
};
const skipped = (skip_reason: string): Study => ({ part: 'cube', material: 'PETG', skip_reason, detail: 'the helper’s words' });
const ran = (over: object = {}, checks: object[] = []): PieceRun => ({
  run_id: 1, piece_version: 1, started_at: '', finished_at: '',
  run_output: { run_outcome: 'ran', exit_code: 0, report: { checks }, ...over } as PieceRun['run_output'],
});

test('a solved study says where it is weakest and what is needed', () => {
  assert.equal(studyText(solved), 'PETG bracket: holds 1.78 times the load, needs 2');
});

test('a skipped study says why and gives no number', () => {
  assert.equal(studyText(skipped('too_large')), 'PETG cube: not analysed, its mesh is bigger than can be solved here');
  assert.equal(studyText(skipped('not_asked')), 'PETG cube: not part of this simulation');
  assert.equal(studyText(skipped('new_reason')), 'PETG cube: not analysed, the helper’s words');
});

const fea = (studies: Study[] | null, run: PieceRun = ran()): PieceSimulation => ({ profile: 'fea', run, studies });
const moved = (motions: Motion[] | null, run: PieceRun = ran()): PieceSimulation => ({ profile: 'motion', run, motions });

test('a run with nothing to list says which way', () => {
  assert.equal(noResultText(fea(null, { ...ran(), run_output: null })), 'The simulation has no result.');
  assert.equal(noResultText(fea(null, ran({ run_outcome: 'timed_out', exit_code: null }))), 'The simulation did not finish.');
  assert.equal(noResultText(moved(null, ran({ exit_code: 1 }))), 'The simulation did not finish.');
  assert.equal(noResultText(fea(null)), 'The simulation’s results could not be read.');
  assert.equal(noResultText(moved(null)), 'The simulation’s results could not be read.');
  assert.equal(noResultText(fea([])), 'The script declares no study, so nothing was solved.');
  assert.equal(noResultText(moved([])), 'The script declares no motion, so nothing was moved.');
  assert.equal(noResultText(fea([solved])), null);
});

const hit = (from_share: number, to_share: number, as_drawn = false) => ({ a: 'lid', b: 'post', from_share, to_share, as_drawn });
const swept = (hits: ReturnType<typeof hit>[], gap: { a: string; b: string; gap_mm: number; at_share: number } | null = null): Motion => ({ motion: 'open', hits, gap });
const gap = (gap_mm: number) => ({ a: 'lid', b: 'rail', gap_mm, at_share: 0.25 });

test('a motion that hits says what and how far through, and whether they overlap as drawn', () => {
  assert.equal(motionText(swept([hit(80 / 180, 100 / 180)], gap(8))), 'open: lid and post overlap, first at 44% of the way, last at 56% (clear as drawn)');
  assert.equal(motionText(swept([hit(0.5, 0.5, true)])), 'open: lid and post overlap at 50% of the way (they overlap as drawn too)');
  assert.equal(motionText(swept([hit(0, 0), hit(1, 1)])),
    'open: lid and post overlap at 0% of the way (clear as drawn) · lid and post overlap at 100% of the way (clear as drawn)');
});

test('a clear motion says the smallest gap, or that it was not measured', () => {
  assert.equal(motionText(swept([], gap(8))), 'open: nothing overlaps; the smallest gap is 8 mm, between lid and rail, at 25% of the way');
  assert.equal(motionText(swept([], gap(0))), 'open: nothing overlaps; lid and rail touch at 25% of the way');
  assert.equal(motionText(swept([])), 'open: nothing overlaps; the smallest gap was not measured');
});

test('a skipped motion says why and gives no number', () => {
  const skip = (skip_reason: string): Motion => ({ motion: 'open', skip_reason, detail: 'the helper’s words' });
  assert.equal(motionText(skip('too_many_steps')), 'open: not checked, it has more steps than can be checked here');
  assert.equal(motionText(skip('over_time')), 'open: not checked, checking it took too long');
  assert.equal(motionText(skip('nothing_to_hit')), 'open: not checked, no part shown moves against another');
  assert.equal(motionText(skip('not_asked')), 'open: not part of this simulation');
  assert.equal(motionText(skip('new_reason')), 'open: not checked, the helper’s words');
  assert.equal(motionVerdictOf(ran({}, [{ name: 'motion_overlap:open', verdict: 'pass' }]), skip('over_time')), null);
});

test('a motion’s verdict is the app’s check of that motion', () => {
  const run = ran({}, [{ name: 'motion_overlap:shut', verdict: 'pass' }, { name: 'motion_overlap:open', verdict: 'fail' }]);
  assert.equal(motionVerdictOf(run, swept([hit(0, 1)])), 'fail');
  assert.equal(motionVerdictOf(ran(), swept([])), null);
});

test('the verdict is the app’s check of that study, and none is made up', () => {
  const check = { name: 'fea_safety_factor:bracket', actual: 1.78, verdict: 'fail' };
  assert.equal(verdictOf(ran({}, [check]), solved), 'fail');
  assert.equal(verdictOf(ran({}, [{ ...check, name: 'fea_safety_factor:other' }]), solved), null);
  assert.equal(verdictOf(ran({}, [check]), skipped('too_large')), null);
});

test('only a solved study or a swept motion counts', () => {
  assert.equal(anySolved([fea([skipped('too_large')]), fea([solved])]), true);
  assert.equal(anySolved([fea([skipped('too_large')]), fea(null)]), false);
  assert.equal(anySolved([moved([{ motion: 'open', skip_reason: 'over_time', detail: '' }])]), false);
  assert.equal(anySolved([moved([swept([])])]), true);
});
