import assert from 'node:assert/strict';
import { test } from 'node:test';
import { canSave, type Seen } from './pick.ts';

const ready: Seen = { state: 'ready', names: [{ discord_id: '51', name: 'ashley' }] };

test('a pick saves only when both are made, the channel was read, and it differs from what is stored', () => {
  assert.equal(canSave('9', '51', ready, null), true);
  assert.equal(canSave('9', '51', ready, { server_id: '9', home_channel_id: '51' }), false);
  assert.equal(canSave('9', '51', ready, { server_id: '9', home_channel_id: '52' }), true);
  assert.equal(canSave('9', '', ready, null), false);
  assert.equal(canSave('9', '51', { state: 'unknown' }, null), false);
  assert.equal(canSave('9', '77', ready, null), false);
});
