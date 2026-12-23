import assert from 'node:assert/strict';
import { test } from 'node:test';
import { escapeHtml, lineWords, markLines } from './lines.ts';

const MARK = '<mark class="code-mark">';

test('one line is named alone and a run by its ends', () => {
  assert.equal(lineWords({ first: 12, last: 12 }), 'line 12');
  assert.equal(lineWords({ first: 12, last: 18 }), 'lines 12 to 18');
});

test('the mark holds the lines and their newline, first, middle and last', () => {
  assert.equal(markLines('a\nb\nc\nd', { first: 1, last: 1 }), `${MARK}a\n</mark>b\nc\nd`);
  assert.equal(markLines('a\nb\nc\nd', { first: 2, last: 3 }), `a\n${MARK}b\nc\n</mark>d`);
  assert.equal(markLines('a\nb\nc\nd', { first: 4, last: 4 }), `a\nb\nc\n${MARK}d</mark>`);
});

test('a blank line can be marked alone', () => {
  assert.equal(markLines('a\n\nc', { first: 2, last: 2 }), `a\n${MARK}\n</mark>c`);
});

test('a span that runs over an edge of the mark is closed before it and opened again inside', () => {
  const html = '<span class="hljs-string">one\ntwo\nthree</span>';
  assert.equal(markLines(html, { first: 2, last: 2 }),
    `<span class="hljs-string">one\n</span>${MARK}<span class="hljs-string">two\n</span></mark><span class="hljs-string">three</span>`);
});

test('code shown plain is text, never markup', () => {
  assert.equal(escapeHtml('a <b> & c'), 'a &lt;b&gt; &amp; c');
});
