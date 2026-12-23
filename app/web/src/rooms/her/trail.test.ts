import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { ChatConversationTurn, SearchedSource } from '../../api/types';
import { foldOf } from './fold.ts';
import { storedLine } from './overlay.ts';
import { trailOf } from './trail.ts';

const at = (find_source: SearchedSource['find_source'], found_count: number | null, missed = false): SearchedSource =>
  ({ find_source, found_count, missed });

test('each source that answered is named with its count, in the order Find lists them', () => {
  assert.deepEqual(trailOf([at('transaction', 0), at('memory', 3), at('conversation', 2)]),
    { looked: 'Looked in what she knows (3), your conversations (2) and the ledger (none).', unreached: null });
});

test('a source that could not be reached is never one that found nothing', () => {
  assert.deepEqual(trailOf([at('memory', 0), at('print', null, true), at('transaction', null, true)]),
    { looked: 'Looked in what she knows (none).', unreached: "Couldn't reach the print library or the ledger." });
  assert.deepEqual(trailOf([at('transaction', null, true)]), { looked: null, unreached: "Couldn't reach the ledger." });
});

test('a source one of several searches missed keeps its count and says so', () => {
  assert.deepEqual(trailOf([at('transaction', 4, true)]),
    { looked: 'Looked in the ledger (4).', unreached: "Couldn't reach the ledger every time." });
});

test('the trail folds away with the detail', () => {
  assert.deepEqual(foldOf(null, undefined, [at('memory', 1)]), { pictures: 0, note: true });
});

test('a turn from a build before the trail still loads', () => {
  const old = { id: 1, author: 'ashley', text: 'hi', at: '2026-11-01T00:00:00Z', brought_up: [], answer_choices: [] };
  assert.equal(storedLine(old as unknown as ChatConversationTurn).searched, undefined);
});
