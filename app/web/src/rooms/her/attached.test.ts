import assert from 'node:assert/strict';
import { test } from 'node:test';
import { attachedOn, pastedOn, unattachedOn } from './attached.ts';

test('a paste is kept per thread, a second joins it after a blank line, and it clears', () => {
  pastedOn('a', 'one');
  pastedOn('a', 'two');
  assert.equal(attachedOn('a'), 'one\n\ntwo');
  assert.equal(attachedOn('b'), null);
  unattachedOn('a');
  assert.equal(attachedOn('a'), null);
});
