import assert from 'node:assert/strict';
import { test } from 'node:test';
import { escapeHtml, markLines } from './lines.ts';

const MARK = '<mark class="code-mark">';

test('the mark holds the lines and their newline, first, middle and last', () => {
  assert.equal(markLines('a\nb\nc\nd', { first: 1, last: 1 }), `${MARK}a\n</mark>b\nc\nd`);
  assert.equal(markLines('a\nb\nc\nd', { first: 2, last: 3 }), `a\n${MARK}b\nc\n</mark>d`);
  assert.equal(markLines('a\nb\nc\nd', { first: 4, last: 4 }), `a\nb\nc\n${MARK}d</mark>`);
});

test('code shown plain is text, never markup', () => {
  assert.equal(escapeHtml('a <b> & c'), 'a &lt;b&gt; &amp; c');
});
