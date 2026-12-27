import assert from 'node:assert/strict';
import { test } from 'node:test';
import { confirmsRemoval } from './remove.ts';

test('the name confirms it however it is cased or spaced, and nothing else does', () => {
  assert.equal(confirmsRemoval(' home assistant ', 'Home Assistant'), true);
  assert.equal(confirmsRemoval('Home', 'Home Assistant'), false);
  assert.equal(confirmsRemoval('', 'Home Assistant'), false);
});
