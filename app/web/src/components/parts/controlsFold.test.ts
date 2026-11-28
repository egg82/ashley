import assert from 'node:assert/strict';
import { test } from 'node:test';
import { foldControls } from './controlsFold.ts';

test('a list that fits is shown whole with no More tile', () => {
  assert.deepEqual(foldControls([1, 2, 3], 6, false), { shown: [1, 2, 3], more: false });
  assert.deepEqual(foldControls([1, 2, 3], 3, false), { shown: [1, 2, 3], more: false });
});

test('a longer list folds to leave room for the More tile, and opens to everything', () => {
  const all = [1, 2, 3, 4, 5, 6, 7, 8];
  assert.deepEqual(foldControls(all, 6, false), { shown: [1, 2, 3, 4, 5], more: true });
  assert.deepEqual(foldControls(all, 6, true), { shown: all, more: true });
});
