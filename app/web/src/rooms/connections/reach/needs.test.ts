import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { ConnectionKindInfo, HouseholdConnection } from '../../../api/types';
import { needOf } from './needs.ts';

const conn = (over: Partial<HouseholdConnection>): HouseholdConnection => ({
  id: 1, kind: 'gitlab', label: '', base_url: '', added_by: { id: 1, household_id: 1, name: 'Sam', admin: true }, added_at: '', checked_at: '',
  personal: true, needs: null, scopes: [], missing_scopes: [], resources: [], can_hand_over: false, can_take_back: false, can_change: true, description: '', ...over,
});
const kind = (over: Partial<ConnectionKindInfo>): ConnectionKindInfo => ({
  name: 'gitlab', title: 'GitLab', what: '', blurb: '', connected: '', removed: '', holders: ['person'], most: 1, picks_catalogue_provider: false, takes_description: false, takes_address: true,
  address_placeholder: '', secret_field: 'token', secret_label: '', secret_noun: 'token', connect: 'pasted', set_up: true, has_settings: false, ...over,
});

test('a connection that stopped working, or lacks a permission, asks for the one thing that mends it, and a sound one for nothing', () => {
  const google = kind({ name: 'google', title: 'Google', connect: 'oauth' });
  const calendar = 'https://www.googleapis.com/auth/calendar.readonly';
  const mail = 'https://www.googleapis.com/auth/gmail.modify';
  const fix = (over: Partial<HouseholdConnection>, of: ConnectionKindInfo) => needOf(conn({ kind: of.name, ...over }), of)?.fix;
  assert.equal(needOf(conn({}), kind({})), null);
  assert.equal(fix({ needs: 'reconnect' }, kind({})), 'replace');
  assert.equal(fix({ needs: 'reconnect' }, google), 'oauth');
  assert.equal(fix({ missing_scopes: [calendar] }, google), 'oauth');
  assert.equal(fix({ missing_scopes: [mail, calendar] }, google), 'oauth');
  assert.equal(fix({ needs: 'login' }, kind({ name: 'proton', title: 'Proton Mail', connect: 'bridge' })), 'login');
});
