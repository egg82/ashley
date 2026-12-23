import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { lookOf, startKey, waits } from './interactive.ts';

const marked = { id: 3, piece_version: 2, outside: true };

test('a marked page waits until this version on this bench is started; an unmarked one never does', () => {
  assert.equal(waits(1, marked, new Set()), true);
  assert.equal(waits(1, marked, new Set([startKey(1, marked)])), false);
  assert.equal(waits(1, { ...marked, piece_version: 3 }, new Set([startKey(1, marked)])), true);
  assert.equal(waits(2, marked, new Set([startKey(1, marked)])), true);
  assert.equal(waits(1, { ...marked, outside: false }, new Set()), false);
});

test('her page is handed this look under its own names', () => {
  const read = lookOf((name) => (name === 'color-scheme' ? 'dark' : ` <${name}> `));
  assert.equal(read.scheme, 'dark');
  assert.deepEqual(read.vars, { '--ink': '<--ink>', '--muted': '<--muted>', '--paper': '<--card>', '--raised': '<--hover>', '--rule': '<--edge>', '--accent': '<--blue>', '--font': '<--f-body>' });
});

test('the card frames the sealed document with scripts and nothing more', () => {
  const card = readFileSync(new URL('./InteractiveView.tsx', import.meta.url), 'utf8');
  assert.deepEqual(card.match(/sandbox="[^"]*"/g), ['sandbox="allow-scripts"']);
});
