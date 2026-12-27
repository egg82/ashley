import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { BenchPiece, ReportPart } from '../../api/types';
import { markedOn, pointingOf, tapOn } from './thisOne.ts';

const part = (name: string, lo: number[], hi: number[]) => ({ name, bbox_min: lo, bbox_max: hi }) as ReportPart;
const PARTS = [part('top plate', [0, 0, 90], [80, 30, 98]), part('gusset', [0, 10, 0], [8, 20, 90])];
const model = (pointer: { seq: number; part: string } | null, id = 4) =>
  ({ id, last_run: { run_output: { report: { parts: PARTS } } }, part_pointer: pointer }) as unknown as BenchPiece;

test('a tap on another piece, or a part the run no longer reports, marks nothing here', () => {
  assert.equal(markedOn(model(null, 4), tapOn(model(null, 5), 'gusset')), null);
  assert.equal(markedOn(model({ seq: 3, part: 'old bracket' }), null), null);
});

test('a message carries the tap only while it is still this one', () => {
  const piece = model(null);
  const tap = tapOn(piece, 'gusset');
  assert.deepEqual(pointingOf(tap, new Map([[4, piece]])), { pointing: 4, part: 'gusset' });
  assert.equal(pointingOf(tap, new Map([[4, model({ seq: 2, part: 'top plate' })]])), null);
  assert.equal(pointingOf(tap, new Map()), null);
  assert.equal(pointingOf(null, new Map([[4, piece]])), null);
});
