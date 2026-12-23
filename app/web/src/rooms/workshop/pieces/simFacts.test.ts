import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { PieceRun } from '../../../api/types.ts';
import { anySolved, noStudiesText, studyText, verdictOf, type Study } from './simFacts.ts';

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
  assert.equal(studyText(solved), 'PETG bracket: weakest at 1.78 times the load, 2 needed');
});

test('a skipped study says why and gives no number', () => {
  assert.equal(studyText(skipped('too_large')), 'PETG cube: not analysed, its mesh is bigger than can be solved here');
  assert.equal(studyText(skipped('not_asked')), 'PETG cube: not part of this simulation');
  assert.equal(studyText(skipped('new_reason')), 'PETG cube: not analysed, the helper’s words');
});

test('a run with nothing to list says which way', () => {
  assert.equal(noStudiesText({ ...ran(), run_output: null }, null), 'The simulation has no result.');
  assert.equal(noStudiesText(ran({ run_outcome: 'timed_out', exit_code: null }), null), 'The simulation did not finish.');
  assert.equal(noStudiesText(ran({ exit_code: 1 }), null), 'The simulation did not finish.');
  assert.equal(noStudiesText(ran(), null), 'The simulation’s results could not be read.');
  assert.equal(noStudiesText(ran(), []), 'The script declares no study, so nothing was solved.');
  assert.equal(noStudiesText(ran(), [solved]), null);
});

test('the verdict is the app’s check of that study, and none is made up', () => {
  const check = { name: 'fea_safety_factor:bracket', actual: 1.78, verdict: 'fail' };
  assert.equal(verdictOf(ran({}, [check]), solved), 'fail');
  assert.equal(verdictOf(ran({}, [{ ...check, name: 'fea_safety_factor:other' }]), solved), null);
  assert.equal(verdictOf(ran({}, [check]), skipped('too_large')), null);
});

test('only a solved study counts as one', () => {
  const sim = (studies: Study[] | null) => ({ profile: 'fea', run: ran(), studies });
  assert.equal(anySolved([sim([skipped('too_large')]), sim([solved])]), true);
  assert.equal(anySolved([sim([skipped('too_large')]), sim(null)]), false);
});
