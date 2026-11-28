import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { ListedDevice } from '../../../api/types';
import { canSave, houseCandidates, houseOf, said, type Seen } from './pick.ts';

const device = (id: number, form: ListedDevice['form'], takes_controls = false): ListedDevice =>
  ({ id, name: `d${id}`, place: 'hall', form, audience: 'household', medium: 'text', takes_controls });

test('only a plain device without touch controls may be the house', () => {
  const all = [device(1, 'satellite'), device(2, 'other'), device(3, 'other', true), device(4, 'discord_server'), device(5, 'house')];
  assert.deepEqual(houseCandidates(all).map((d) => d.id), [2]);
  assert.equal(houseOf(all)?.id, 5);
  assert.equal(houseOf([device(2, 'other')]), null);
});

const ready: Seen = { state: 'ready', names: [{ discord_id: '51', name: 'ashley' }] };

test('a pick saves only when both are made, the channel was read, and it differs from what is stored', () => {
  assert.equal(canSave('9', '51', ready, null), true);
  assert.equal(canSave('9', '51', ready, { server_id: '9', home_channel_id: '51' }), false);
  assert.equal(canSave('9', '51', ready, { server_id: '9', home_channel_id: '52' }), true);
  assert.equal(canSave('9', '', ready, null), false);
  assert.equal(canSave('9', '51', { state: 'unknown' }, null), false);
  assert.equal(canSave('9', '77', ready, null), false);
});

test('each refusal has its own words', () => {
  const words = (['admin_only', 'refused', 'unavailable', 'failed'] as const).map(said);
  assert.equal(new Set(words).size, 4);
});
