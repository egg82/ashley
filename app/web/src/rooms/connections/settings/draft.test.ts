import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { SettingEntry } from '../../../api/types';
import { draftOf, entriesOf, LIST, same, withIds } from './draft.ts';

const stored: SettingEntry[] = [
  { key: 'reads', ids: ['script.a'], per_action: [] },
  { key: 'household_reads', ids: [], per_action: [{ action: 'todo.get_items', ids: ['todo.inbox'] }] },
];

test('what was read is what would be sent', () => {
  assert.deepEqual(entriesOf(draftOf(stored)), stored);
});

test('a setting or an action with nothing picked is left out of the request, and only a pick makes a draft differ', () => {
  const draft = draftOf(stored);
  assert.deepEqual(entriesOf(withIds(draft, 'reads', LIST, [])).map((e) => e.key), ['household_reads']);
  assert.deepEqual(entriesOf(withIds(draft, 'household_reads', 'todo.other', [])), stored);
  assert.ok(same(withIds(draft, 'consequential_entities', LIST, []), draft));
  assert.ok(!same(draft, withIds(draft, 'reads', LIST, ['script.a', 'script.b'])));
});
