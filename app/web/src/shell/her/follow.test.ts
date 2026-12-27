import assert from 'node:assert/strict';
import { test } from 'node:test';
import { follow, type PageState } from './follow.ts';

const idle: PageState = { focusedText: null, editing: false, ownBench: null };

test('a page never moves out from under the person: typing or editing waits', () => {
  assert.equal(follow('/', '/project/3', { ...idle, focusedText: 'half a sente' }), 'wait');
  assert.equal(follow('/project/3', '/workshop', { ...idle, editing: true }), 'wait');
});
