import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { Line } from '../her/overlay';
import type { Talk } from './openChat';
import { captionOf } from './stage.ts';

const line = (key: string, author: Line['author'], text: string): Line => ({ key, author, text, at: '2026-12-20T10:00:00Z' });
const talk = (lines: Line[], pieces: [number, number[]][]): Talk => ({ conversation: 1, at: '2026-12-20T10:00:00Z', lines, pieces: new Map(pieces) });

const talks = [
  talk([line('a', 'person', 'hi'), line('b', 'ashley', 'old answer')], [[2, [41]]]),
  talk([line('c', 'ashley', 'newest answer'), line('d', 'person', 'thanks')], [[4, [42, 43]], [6, [41, 44]]]),
];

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
