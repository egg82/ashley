import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { HouseholdConnection } from '../../../api/types';
import { holdsLine } from './holder.ts';

const conn = (over: Partial<HouseholdConnection>): HouseholdConnection => ({
  id: 1, kind: 'x', label: '', base_url: '', added_by: { id: 1, household_id: 1, name: 'Sam', admin: true }, added_at: '', checked_at: '',
  personal: true, needs: null, scopes: [], missing_scopes: [], resources: [], can_hand_over: false, can_take_back: false, can_change: true, description: '', ...over,
});

test('who may use it follows who holds it', () => {
  assert.equal(holdsLine(conn({})), 'used only in Sam’s own chats');
  assert.equal(holdsLine(conn({ personal: false })), 'anyone at home can ask her to use it');
});
