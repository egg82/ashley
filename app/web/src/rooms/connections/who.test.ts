import assert from 'node:assert/strict';
import { test } from 'node:test';
import { sharedFor, whoOf } from './who.ts';

test('a mailbox reads as who may see it, and choosing the other side sends that side once', () => {
  assert.deepEqual([whoOf(false), whoOf(true)], ['me', 'household']);
  assert.equal(sharedFor(false, 'household'), true);
  assert.equal(sharedFor(true, 'me'), false);
  assert.equal(sharedFor(false, 'me'), null);
  assert.equal(sharedFor(true, 'household'), null);
});
