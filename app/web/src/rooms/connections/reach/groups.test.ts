import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { HouseholdConnection } from '../../../api/types';
import { groupsOf } from './groups.ts';

const conn = (id: number, kind: string): HouseholdConnection => ({
  id, kind, label: '', base_url: '', added_by: null, added_at: '', checked_at: '', personal: false, needs: null,
  scopes: [], missing_scopes: [], resources: [], can_hand_over: false, can_take_back: false, can_change: true, description: '',
});

test('a kind no group names is still shown, last', () => {
  const groups = groupsOf([conn(1, 'sure'), conn(2, 'someday')]);
  assert.deepEqual(groups.map((g) => g.id), ['money', 'other']);
  assert.equal(groups[1]!.items[0]!.id, 2);
});
