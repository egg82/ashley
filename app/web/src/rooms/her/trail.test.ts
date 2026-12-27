import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { SearchedSource } from '../../api/types';
import { foldOf } from './fold.ts';
import { trailOf } from './trail.ts';

const at = (find_source: SearchedSource['find_source'], found_count: number | null, missed = false): SearchedSource =>
  ({ find_source, found_count, missed });

test('a source that could not be reached is never one that found nothing, and the line saying so is kept', () => {
  assert.deepEqual(trailOf([at('memory', 0), at('print', null, true), at('transaction', null, true)]),
    { looked: 'Looked in what she knows (none).', unreached: "Couldn't reach the print library or the ledger." });
  assert.deepEqual(trailOf([at('transaction', null, true)]), { looked: null, unreached: "Couldn't reach the ledger." });
  assert.deepEqual(trailOf([at('transaction', 4, true)]),
    { looked: 'Looked in the ledger (4).', unreached: "Couldn't reach the ledger every time." });
  assert.deepEqual(foldOf(null, undefined, [at('transaction', null, true)]), { pictures: 0, note: true });
});
