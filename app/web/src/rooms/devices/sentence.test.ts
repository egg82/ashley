import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { ListedDevice } from '../../api/types';
import { itDoes, kindOf, whoMark } from './sentence.ts';

const dev = (patch: Partial<ListedDevice>): ListedDevice =>
  ({ id: 1, name: 'Hall tablet', place: 'hallway', form: 'other', audience: 'present', medium: 'text', takes_controls: false, ...patch });

test('each device is named for what it is', () => {
  assert.equal(kindOf(dev({ form: 'satellite', medium: 'spoken' })), 'Voice satellite');
  assert.equal(kindOf(dev({ form: 'discord_server' })), 'Discord server');
  assert.equal(kindOf(dev({ form: 'house' })), 'The house itself');
  assert.equal(kindOf(dev({ takes_controls: true })), 'Touch screen');
  assert.equal(kindOf(dev({})), 'Text screen');
  assert.equal(kindOf(dev({ medium: 'spoken' })), 'Hears and speaks');
});

test('who a device is for reads in one or two words, and a spoken one hears', () => {
  assert.deepEqual((['household', 'present', 'owner'] as const).map(whoMark), ['Shared', "Whoever's there", "One person's"]);
  assert.equal(itDoes(dev({ medium: 'spoken' })), 'Hears and speaks');
  assert.equal(itDoes(dev({})), 'Shows text');
});
