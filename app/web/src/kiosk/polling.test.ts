import assert from 'node:assert/strict';
import { test } from 'node:test';
import { polled } from './polling.ts';

test('with the feed down everything is read on its timer, and the glance always, since nothing announces who is home', () => {
  const parts = ['conversation', 'layout', 'glance'] as const;
  assert.deepEqual(parts.map((p) => polled(p, false)), [true, true, true]);
  assert.deepEqual(parts.map((p) => polled(p, true)), [false, false, true]);
});
