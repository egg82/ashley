import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { lookOf, stalledIn, starting, startKey, waits } from './interactive.ts';

const marked = { id: 3, piece_version: 2, outside: true };

test('a marked page waits until this version on this bench is started; an unmarked one never does', () => {
  const none = new Set<string>();
  assert.equal(waits(1, marked, none, none), 'outside');
  assert.equal(waits(1, marked, new Set([startKey(1, marked)]), none), null);
  assert.equal(waits(1, { ...marked, piece_version: 3 }, new Set([startKey(1, marked)]), none), 'outside');
  assert.equal(waits(2, marked, new Set([startKey(1, marked)]), none), 'outside');
  assert.equal(waits(1, { ...marked, outside: false }, none, none), null);
});

test('a page that never got through its start waits when the client next loads, until it is started or runs', () => {
  const held: Record<string, string> = { 'ashley.motion': 'full' };
  // An own-key view of `held`, as a browser's Storage lists its keys.
  const storage = () => Object.assign(Object.create({
    setItem: (k: string, v: string) => { held[k] = v; }, removeItem: (k: string) => { delete held[k]; },
  }), held) as Storage;
  const plain = { ...marked, outside: false };
  const key = startKey(1, plain);
  const strike = starting(storage, key);
  const stalled = stalledIn(storage);
  assert.deepEqual([...stalled], [key]);
  assert.equal(waits(1, plain, new Set(), stalled), 'stalled');
  assert.equal(waits(1, plain, new Set([key]), stalled), null);
  strike();
  assert.deepEqual([...stalledIn(storage)], []);
});

test('a browser that blocks storage still starts pages', () => {
  const blocked = () => { throw new Error('blocked'); };
  assert.deepEqual([...stalledIn(blocked)], []);
  starting(blocked, 'a')();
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
