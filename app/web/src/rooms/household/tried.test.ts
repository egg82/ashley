import assert from 'node:assert/strict';
import { test } from 'node:test';
import { triedAgo } from './tried.ts';

const now = Date.parse('2026-11-28T12:00:00Z');

test('a try reads as how long ago it was, in the largest whole unit', () => {
  assert.equal(triedAgo('2026-11-28T11:59:40Z', now), 'just now');
  assert.equal(triedAgo('2026-11-28T11:46:00Z', now), '14 minutes ago');
  assert.equal(triedAgo('2026-11-28T11:00:00Z', now), '1 hour ago');
  assert.equal(triedAgo('2026-11-26T12:00:00Z', now), '2 days ago');
});

test('a clock a little ahead of the server is just now, not a negative age', () => {
  assert.equal(triedAgo('2026-11-28T12:00:30Z', now), 'just now');
});
