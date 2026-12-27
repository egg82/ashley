import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import type { CircuitBoard, RunCircuit } from '../../../api/types';
import { boardTone, boardTally, boardVerdict, loweredTexts, unknownTexts } from './boardFacts.ts';
import { schematicDone, schematicVerdict } from './circuitFacts.ts';

// The API's own reading of the readouts captured from the circuit image; `tests/test_board_report.py` holds them to it.
const CIRCUITS = JSON.parse(readFileSync('harness/pieces/circuits.json', 'utf8')) as Record<string, RunCircuit>;
const board = (name: string): CircuitBoard => CIRCUITS[name]!.board!;

test('only a board with nothing against it is said to have passed', () => {
  assert.equal(boardVerdict(board('passed')), 'The board passed the checks');
  for (const name of ['errors', 'unrouted', 'no_room']) assert.equal(boardVerdict(board(name)), 'The board did not pass the checks');
});

test('a pass on a lowered minimum says so and gives both numbers', () => {
  assert.deepEqual([board('passed'), board('lowered'), board('errors'), { ...board('passed'), lowered: null }].map(boardTone), [true, undefined, false, undefined]);
  assert.equal(boardVerdict(board('lowered')), "The board passed only with minimums below KiCad's own");
  assert.deepEqual(loweredTexts(board('lowered')), ["Smallest drilled hole allowed: 0.2 mm. KiCad's own minimum is 0.3 mm."]);
  assert.deepEqual(loweredTexts(board('passed')), []);
  const near = { ...board('lowered'), lowered: [{ rule: 'min_track_width', used_mm: 0.199999, default_mm: 0.2 }] };
  assert.deepEqual(loweredTexts(near), ["Smallest track width allowed: 0.199999 mm. KiCad's own minimum is 0.2 mm."]);
});

test('minimums that could not be compared are not known, not fine', () => {
  const b = { ...board('passed'), lowered: null };
  assert.match(boardVerdict(b), /could not be compared/);
  assert.deepEqual(unknownTexts(b), ["which minimums are below KiCad's own"]);
});

test('what was not found out is named and never counted as none', () => {
  assert.equal(unknownTexts(board('no_room')).length, 5);
  assert.equal(boardTally(board('no_room')), '');
  assert.deepEqual(unknownTexts(board('passed')), []);
  assert.equal(boardTally(board('errors')), '3 design rule errors · 0 errors against the schematic · 7 warnings · 0 unrouted');
  assert.match(boardTally(board('unrouted')), /1 unrouted$/);
});

test('a board that failed does not make its schematic one that did', () => {
  assert.equal(schematicVerdict(CIRCUITS['errors']!), 'The schematic passed the checks');
  const both = { ...CIRCUITS['errors']!, not_done: ['erc_errors', 'board'] as RunCircuit['not_done'] };
  assert.equal(schematicDone(both), false);
  assert.equal(schematicVerdict(CIRCUITS['no_board']!), 'Passed the checks');
});
