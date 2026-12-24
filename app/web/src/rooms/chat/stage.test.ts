import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { BenchPiece } from '../../api/types';
import type { Line } from '../her/overlay';
import type { Talk } from './openChat';
import { captionOf, herPick, newest, resultIds, resultsOf, staged } from './stage.ts';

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
  assert.equal(captionOf(talks, false).hers?.text, 'newest answer');
  assert.equal(captionOf([talk([line('x', 'person', 'hello')], [])], false).hers, null);
});

test("the newest turn's model takes the stage over a later piece of the same turn", () => {
  const byId = new Map([41, 42, 43, 44].map((id) => [id, piece(id)]));
  assert.equal(newest(talks, byId, () => false)?.id, 44);
  assert.equal(newest(talks, byId, (p) => p.id === 41)?.id, 41);
  assert.equal(newest(talks, new Map(), () => true), null);
});

test('the newest is staged unless one is picked that is still there', () => {
  const all = [41, 42, 43].map(piece);
  const held = new Map([...all, piece(50)].map((p) => [p.id, p]));
  assert.equal(staged(held, all, null, null)?.id, 43);
  assert.equal(staged(held, all, null, all[1]!)?.id, 42);
  assert.equal(staged(held, all, 41, all[1]!)?.id, 41);
  assert.equal(staged(held, all, 50, all[1]!)?.id, 50);
  assert.equal(staged(held, all, 99, null)?.id, 43);
  assert.equal(staged(held, [], null, null), null);
});

test("yours is the person's last line, on its way or left without a reply too", () => {
  const sent = { ...line('e', 'person', 'on its way') };
  assert.equal(captionOf(talks, false).yours?.text, 'thanks');
  assert.equal(captionOf([...talks, talk([sent], [])], false).yours, sent);
  assert.equal(captionOf([talk([{ ...sent, missed: 'failed' }], [])], false).yours?.missed, 'failed');
  assert.equal(captionOf([...talks, talk([line('f', 'household', 'Kit is home')], [])], false).yours?.text, 'thanks');
  assert.equal(captionOf([], false).yours, null);
});

test('answers are offered only while her line is the newest and she is not thinking', () => {
  const asks: Line = { ...line('q', 'ashley', 'Thicker?'), choices: ['Yes', 'No'] };
  const offered = (lines: Line[][], thinking = false) => captionOf(lines.map((l) => talk(l, [])), thinking).choices;
  assert.deepEqual(offered([[asks]]), ['Yes', 'No']);
  assert.deepEqual(offered([[asks]], true), []);
  assert.deepEqual(offered([[asks, line('r', 'person', 'Yes')]]), []);
  assert.deepEqual(offered([[asks], [line('r', 'person', 'later')]]), []);
  assert.deepEqual(offered([[asks, line('s', 'ashley', 'Done.')]]), []);
});

test('her line from before an agreement is past, unless something on it still waits, and she is not past once she answers', () => {
  const held = line('h', 'ashley', 'held');
  const agreeing: Line = { ...line('g', 'person', 'yes'), agreed: { interrupted: false, carried: [{ summary: 'Turn on the lamp', status: 'ran' }] } };
  const past = (...lines: Line[][]) => captionOf(lines.map((l) => talk(l, [])), false).past;
  assert.equal(past([held, agreeing]), true);
  assert.equal(past([held], [agreeing]), true);
  assert.equal(past([held, agreeing], [line('t', 'person', 'later')]), true);
  assert.equal(past([held, agreeing, line('t', 'person', 'thanks')]), true);
  assert.equal(past([held, line('t', 'person', 'thanks')]), false);
  assert.equal(past([{ ...held, agree: 4 }, agreeing]), false);
  assert.equal(past([held, agreeing, line('n', 'ashley', 'since')]), false);
  assert.equal(past([agreeing, held]), false);
  assert.equal(past([agreeing]), false);
});

test('several calls with different outcomes, and an interrupted run, are past all the same', () => {
  for (const agreed of [
    { interrupted: false, carried: [{ summary: 'a', status: 'failed' }, { summary: 'b', status: 'not_run' }, { summary: 'c', status: 'ran' }] },
    { interrupted: true, carried: [] },
  ] satisfies Line['agreed'][]) {
    const caption = captionOf([talk([line('h', 'ashley', 'held'), { ...line('g', 'person', 'yes'), agreed }], [])], false);
    assert.equal(caption.past, true);
    assert.equal(caption.yours?.agreed, agreed);
  }
});

test('her move of the stage picks on its own chat only, and the newest is followed again', () => {
  const lead = { id: 9 } as BenchPiece;
  assert.equal(herPick(5, 5, 3, lead, null), 3);
  assert.equal(herPick(5, 5, 9, lead, 3), null);
  assert.equal(herPick(5, 5, null, lead, 3), null);
  assert.equal(herPick(5, 6, 3, lead, 4), 4);
});
