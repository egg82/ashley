import assert from 'node:assert/strict';
import { test } from 'node:test';
import { added, offered, removed } from './kinds.ts';

test('a kind added goes last', () => {
  assert.deepEqual(added(['code'], '3d', 3), ['code', '3d']);
});

test('a kind already there, or a bench at its cap, takes none', () => {
  assert.equal(added(['code'], 'code', 3), null);
  assert.equal(added(['a', 'b', 'c'], 'd', 3), null);
});

test('a kind taken off leaves the others in order', () => {
  assert.deepEqual(removed(['a', 'b', 'c'], 'b'), ['a', 'c']);
});

test('only the kinds not on the bench are offered', () => {
  const all = [{ name: 'code', label: 'Code' }, { name: '3d', label: '3D' }];
  assert.deepEqual(offered(all, ['code']), [{ name: '3d', label: '3D' }]);
});
