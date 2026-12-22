import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { BenchPiece } from '../../api/types';
import type { Line } from '../her/overlay';
import type { Talk } from './openChat';
import { captionOf, newest, resultIds, resultsOf, staged } from './stage.ts';

const line = (key: string, author: Line['author'], text: string): Line => ({ key, author, text, at: '2026-12-20T10:00:00Z' });
const talk = (lines: Line[], pieces: [number, number[]][]): Talk => ({ conversation: 1, at: '2026-12-20T10:00:00Z', lines, pieces: new Map(pieces) });
const piece = (id: number) => ({ id, title: `p${id}` }) as BenchPiece;

const talks = [
  talk([line('a', 'person', 'hi'), line('b', 'ashley', 'old answer')], [[2, [41]]]),
  talk([line('c', 'ashley', 'newest answer'), line('d', 'person', 'thanks')], [[4, [42, 43]], [6, [41, 44]]]),
];

test('each result is listed once, in the order the turns made them', () => {
  assert.deepEqual(resultIds(talks), [41, 42, 43, 44]);
});

test('a result the bench no longer holds is left out', () => {
  const held = new Map([41, 43, 44].map((id) => [id, piece(id)]));
  assert.deepEqual(resultsOf(talks, held).map((p) => p.id), [41, 43, 44]);
});

test("her last line is captioned, never the person's", () => {
  assert.equal(captionOf(talks)?.text, 'newest answer');
  assert.equal(captionOf([talk([line('x', 'person', 'hello')], [])]), null);
});

test("the newest turn's model takes the stage over a later piece of the same turn", () => {
  const byId = new Map([41, 42, 43, 44].map((id) => [id, piece(id)]));
  assert.equal(newest(talks, byId, () => false)?.id, 44);
  assert.equal(newest(talks, byId, (p) => p.id === 41)?.id, 41);
  assert.equal(newest(talks, new Map(), () => true), null);
});

test('the newest is staged unless one is picked that is still there', () => {
  const all = [41, 42, 43].map(piece);
  assert.equal(staged(all, null, null)?.id, 43);
  assert.equal(staged(all, null, all[1]!)?.id, 42);
  assert.equal(staged(all, 41, all[1]!)?.id, 41);
  assert.equal(staged(all, 99, null)?.id, 43);
  assert.equal(staged([], null, null), null);
});
