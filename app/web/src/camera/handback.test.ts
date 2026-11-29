import assert from 'node:assert/strict';
import { test } from 'node:test';
import { handBackAt, holds } from './handback.ts';

const EXPIRY = 1000;
const DELAY = 6;

test('still up until the feed expires, and for the delay after it', () => {
  assert.equal(holds(EXPIRY - 1, EXPIRY, DELAY), true);
  assert.equal(holds(EXPIRY, EXPIRY, DELAY), true, 'quiet at expiry, but the screen is not handed back yet');
  assert.equal(holds(EXPIRY + DELAY - 1, EXPIRY, DELAY), true);
});

test('handed back at expiry plus the delay', () => {
  assert.equal(handBackAt(EXPIRY, DELAY), EXPIRY + DELAY);
  assert.equal(holds(EXPIRY + DELAY, EXPIRY, DELAY), false);
});

test('a further detection extends it: a later expiry moves the hand-back later', () => {
  const later = EXPIRY + 30;
  assert.equal(holds(EXPIRY + DELAY, later, DELAY), true, 'the old hand-back moment is now inside the takeover');
  assert.equal(handBackAt(later, DELAY), later + DELAY);
  assert.equal(holds(later + DELAY, later, DELAY), false);
});
