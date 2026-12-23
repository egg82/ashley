import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { RunArtifact, CircuitSpice, RunCircuit, RunOutput } from '../../../api/types';
import { ended } from '../../chat/controls.ts';
import { circuitTally, footprintName, keptFiles, noReadoutText, noSchematicText, spiceRows, splitRules } from './circuitFacts.ts';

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

test('a run with no readout says nothing was checked, and why', () => {
  const of = (files: Record<string, string>, left: string[] = [], outcome = 'ran') =>
    noReadoutText({ run_outcome: outcome, exit_code: 0, files, files_left_out: left } as unknown as RunOutput);
  assert.match(of({}), /left no readout, so nothing was checked/);
  assert.match(of({ 'out/report.json': '{' }), /couldn't be read/);
  assert.match(of({}, ['out/report.json']), /couldn't be read/);
  assert.match(of({}, [], 'timed_out'), /did not finish/);
  assert.match(noReadoutText(null), /left no result/);
});

test('errors are counted and listed apart from warnings', () => {
  const rules = ['warning', 'error', 'exclusion'].map((severity) => ({ rule: severity, severity, count: 1, found_on: [] }));
  const { errors, others } = splitRules(rules);
  assert.deepEqual([errors.map((r) => r.rule), others.map((r) => r.rule)], [['error'], ['warning', 'exclusion']]);
  assert.equal(circuitTally({ erc_errors: 1, erc_warnings: 2 } as unknown as RunCircuit), '1 electrical error · 2 warnings');
});

test('a SPICE value shows its unit, and one that did not come back says so', () => {
  const rows = spiceRows({ numbers: { out: 2.50000004, ratio: 0.5 }, units: { out: 'V' }, failed: { f: 'no_value' } } as unknown as CircuitSpice);
  assert.deepEqual(rows.map((r) => [r.name, r.text, r.failed]), [['out', '2.5 V', false], ['ratio', '0.5', false], ['f', 'no value', true]]);
});
