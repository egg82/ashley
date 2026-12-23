import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { BenchPiece } from '../../../api/types';
import { ordered } from './layout.ts';

const piece = (id: number, order: number): BenchPiece =>
  ({ id, kind: 'note', title: `p${id}`, body: '', piece_version: 1, version_number: 1, version_of: null, placement: { order }, changed_by: id, changed_at: '2026-10-29T12:00:00Z', changed_author: 'person', changed_person_id: 1, last_run: null, simulations: [], automation: null, video: null, reader: null, pointer: null, line_pointer: null, region_pointer: null, part_pointer: null, file: null, site: null, recipe: null, wake: null, outside: false });

test('pieces in their order', () => {
  assert.deepEqual(ordered([piece(3, 2), piece(1, 0), piece(2, 1)]).map((p) => p.id), [1, 2, 3]);
});
