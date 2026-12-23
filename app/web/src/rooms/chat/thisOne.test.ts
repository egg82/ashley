import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { BenchPiece, ReportPart } from '../../api/types';
import { partsAt } from '../workshop/pieces/modelFacts.ts';
import { markedOn, pointingOf, tapOn } from './thisOne.ts';

const part = (name: string, lo: number[], hi: number[]) => ({ name, bbox_min: lo, bbox_max: hi }) as ReportPart;
const PARTS = [part('top plate', [0, 0, 90], [80, 30, 98]), part('gusset', [0, 10, 0], [8, 20, 90])];
const model = (pointer: { seq: number; part: string } | null, id = 4) =>
  ({ id, last_run: { run_output: { report: { parts: PARTS } } }, part_pointer: pointer }) as unknown as BenchPiece;

test("a part's marker sits at the middle of its bounding box", () => {
  assert.deepEqual(partsAt(PARTS).map((p) => [p.name, p.at]), [['top plate', [40, 15, 94]], ['gusset', [4, 15, 45]]]);
});

test('with no tap her pointer is this one, and with neither there is none', () => {
  assert.deepEqual(markedOn(model({ seq: 9, part: 'gusset' }), null), { part: 'gusset', by: 'ashley' });
  assert.equal(markedOn(model(null), null), null);
});

test("the person's tap holds until she points again", () => {
  const before = model({ seq: 9, part: 'gusset' });
  const tap = tapOn(before, 'top plate');
  assert.deepEqual(markedOn(before, tap), { part: 'top plate', by: 'person' });
  assert.deepEqual(markedOn(model({ seq: 12, part: 'gusset' }), tap), { part: 'gusset', by: 'ashley' });
  assert.deepEqual(markedOn(model(null), tapOn(model(null), 'gusset')), { part: 'gusset', by: 'person' });
});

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

test('on a code piece this one is the lines she pointed at', () => {
  const code = (line_pointer: unknown) => ({ id: 6, last_run: null, part_pointer: null, line_pointer, region_pointer: null }) as unknown as BenchPiece;
  assert.deepEqual(markedOn(code({ seq: 3, first: 12, last: 18 }), null), { part: 'lines 12 to 18', by: 'ashley' });
  assert.equal(markedOn(code(null), null), null);
});

test('on an image this one is the part of the picture she outlined', () => {
  const picture = { id: 7, last_run: null, part_pointer: null, line_pointer: null, region_pointer: { seq: 3, x: 0, y: 0, w: 0.5, h: 0.5 } };
  assert.deepEqual(markedOn(picture as unknown as BenchPiece, null), { part: 'the marked part of the picture', by: 'ashley' });
});
