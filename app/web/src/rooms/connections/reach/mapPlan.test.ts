import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { ConnectionKindInfo, HouseholdConnection } from '../../../api/types';
import { planOf } from './mapPlan.ts';

const NOW = Date.parse('2026-11-13T08:00:00Z');
const DAY = 864e5;
const sam = { id: 1, household_id: 1, name: 'Sam', admin: true };
const conn = (id: number, kind: string, over: Partial<HouseholdConnection> = {}): HouseholdConnection => ({
  id, kind, label: '', base_url: '', added_by: sam, added_at: '', checked_at: new Date(NOW - 2 * DAY).toISOString(), personal: false, needs: null,
  scopes: [], missing_scopes: [], resources: [], can_hand_over: false, can_take_back: false, can_change: true, description: '', ...over,
});
const kind = (name: string, holders: ('household' | 'person')[], most = 1): ConnectionKindInfo => ({
  name, title: name, what: '', blurb: '', connected: '', removed: '', holders, most, picks_catalogue_provider: false, takes_description: false, takes_address: false, address_placeholder: '',
  secret_field: 'token', secret_label: '', secret_noun: 'token', connect: 'pasted', set_up: true, has_settings: false,
});

test('a connection sits on its holder’s hub, and a kind not yet held is a ghost on the hub that may hold it', () => {
  const plan = planOf(
    [conn(1, 'sure'), conn(2, 'gitlab', { personal: true })],
    [kind('sure', ['household']), kind('gitlab', ['person']), kind('github', ['person']), kind('ha', ['household']), kind('google', ['household', 'person'])],
    NOW, 'Sam',
  );
  const by = (key: string) => plan.nodes.find((n) => n.key === key);
  assert.equal(by('c1')?.hub, 'household');
  assert.equal(by('c2')?.hub, 'person');
  assert.deepEqual(['kgithub', 'kha', 'kgoogle'].map((k) => [by(k)?.ghost, by(k)?.hub]), [[true, 'person'], [true, 'household'], [true, 'person']]);
  assert.equal(by('ksure'), undefined);
});
