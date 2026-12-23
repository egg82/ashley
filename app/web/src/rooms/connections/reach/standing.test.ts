import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { ConnectionKindInfo, HouseholdConnection } from '../../../api/types';
import { standingOf } from './standing.ts';

const conn = (id: number, over: Partial<HouseholdConnection>): HouseholdConnection => ({
  id, kind: 'sure', label: '', base_url: '', added_by: null, added_at: '', checked_at: '', personal: false, needs: null, scopes: [],
  missing_scopes: [], resources: [], can_hand_over: false, can_take_back: false, can_change: true, description: '', ...over,
});
const kinds = [{ name: 'sure', title: 'Sure', connect: 'pasted', secret_noun: 'key' }] as unknown as ConnectionKindInfo[];

test('nothing connected says so and counts nothing', () => {
  assert.deepEqual(standingOf([], kinds), { needYou: 0, said: 'Nothing is connected yet.' });
});

test('nothing flagged', () => {
  assert.deepEqual(standingOf([conn(1, {}), conn(2, { personal: true })], kinds), { needYou: 0, said: 'Nothing needs you.' });
});

test('the sentence agrees with the count, a missing permission counted too', () => {
  assert.deepEqual(standingOf([conn(1, { needs: 'reconnect' }), conn(2, {})], kinds), { needYou: 1, said: '1 needs you.' });
  const two = standingOf([conn(1, { needs: 'reconnect' }), conn(2, { missing_scopes: ['openid'] })], kinds);
  assert.deepEqual(two, { needYou: 2, said: '2 need you.' });
});
