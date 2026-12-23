import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { RunArtifact, RunOutput } from '../../../api/types';
import { ended } from '../../chat/controls.ts';
import { footprintName, keptFiles, noSchematicText } from './circuitFacts.ts';

const kept = (name: string, media_type: string, url: string | null = `u:${name}`): RunArtifact => (
  { name, size_bytes: 1, media_type, url, expires_at: url ? 1 : null });

test('the files of a run keep their own names, drawings first, and one with no link is left out', () => {
  const got = keptFiles([kept('out/d.kicad_sch', 'text/plain'), kept('out/d.net', 'text/plain', null), kept('out/d.svg', 'image/svg+xml')]);
  assert.deepEqual(got.map((f) => [f.file, f.drawing]), [['d.svg', true], ['d.kicad_sch', false]]);
});

test('a footprint is shown without its library', () => {
  assert.equal(footprintName('Resistor_SMD:R_0603_1608Metric'), 'R_0603_1608Metric');
  assert.equal(footprintName(''), '');
});

const run = (exit_code: number, done: boolean | null) => (
  { run_outcome: 'ran', exit_code, circuit: done === null ? null : { done } } as unknown as RunOutput);

test('a circuit that is not done is never shown as a run that went well', () => {
  assert.deepEqual(ended(run(0, false)), { text: 'Ran', ok: null });
  assert.equal(ended(run(0, true)).ok, true);
  assert.equal(ended(run(0, null)).ok, true);
  assert.equal(ended(run(1, false)).ok, false);
});

test('why there is no schematic', () => {
  assert.match(noSchematicText(false, null), /Not run yet/);
  assert.match(noSchematicText(true, run(0, null)), /made no schematic/);
  assert.match(noSchematicText(true, run(1, null)), /did not finish/);
});
