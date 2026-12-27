import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { ProtonAccount } from '../../api/types';
import { nextOf, sentOf, stateOf } from './protonSteps.ts';

const account = (over: Partial<ProtonAccount>): ProtonAccount => ({
  connection_id: 1, state: 'connected', addresses: [], syncing: false, sync_progress: null, ...over,
});

test('each answer to a login leads to its own next step, and a refusal is never taken for the step to ask', () => {
  const url = 'https://verify.proton.me/?token=t';
  const none = { connection_id: null, addresses: [] };
  assert.deepEqual(nextOf({ step: 'two_factor', ...none }), { to: 'ask', ask: 'two_factor' });
  assert.deepEqual(nextOf({ step: 'mailbox_password', ...none }), { to: 'ask', ask: 'mailbox_password' });
  assert.deepEqual(nextOf({ step: 'connected', connection_id: 4, addresses: ['a@proton.test'] }), { to: 'done' });
  assert.deepEqual(nextOf({ step: 'human_verification', ...none, verification_url: url }), { to: 'verify', url });
  assert.deepEqual(nextOf({ step: 'human_verification', ...none }), { to: 'said', said: 'failed' });
  for (const reason of ['credentials', 'code', 'mailbox_password', 'other'] as const) {
    assert.deepEqual(nextOf({ reason, detail: '' }), { to: 'said', said: reason });
  }
});

test('a password goes to Bridge exactly as typed, spaces and all; only a code loses the spaces around it', () => {
  assert.equal(sentOf('credentials', '  pass word '), '  pass word ');
  assert.equal(sentOf('mailbox_password', ' x '), ' x ');
  assert.equal(sentOf('two_factor', ' 123456 '), '123456');
});

test('an account says whether it is synced, how far it has got, or why it cannot be used', () => {
  assert.equal(stateOf(undefined), null);
  assert.equal(stateOf(account({})), 'Up to date');
  assert.equal(stateOf(account({ syncing: true })), 'Copying mail');
  assert.equal(stateOf(account({ syncing: true, sync_progress: 0.426 })), 'Copying mail, 43%');
  assert.match(stateOf(account({ state: 'signed_out' })) ?? '', /log in again/);
  assert.equal(stateOf(account({ state: 'locked', syncing: true })), 'Locked');
});
