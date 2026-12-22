import assert from 'node:assert/strict';
import { test } from 'node:test';
import { looking, takePointing } from './pointing.ts';

const bench = new Set([1, 2, 3]);

test('a piece held open is pointed at by each send, and nothing is once it is closed', () => {
  looking.value = 3;
  assert.equal(takePointing(bench), 3);
  assert.equal(takePointing(bench), 3);
  looking.value = null;
  assert.equal(takePointing(bench), null);
});

test('a piece that is no longer on the bench is not pointed at', () => {
  looking.value = 9;
  assert.equal(takePointing(bench), null);
});
