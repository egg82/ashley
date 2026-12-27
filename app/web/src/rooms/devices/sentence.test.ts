import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { ListedDevice } from '../../api/types';
import { itDoes, whoMark } from './sentence.ts';

const dev = (patch: Partial<ListedDevice>): ListedDevice =>
  ({ id: 1, name: 'Hall tablet', place: 'hallway', form: 'other', audience: 'present', medium: 'text', takes_controls: false, ...patch });

test('who a device is for reads in one or two words, and a spoken one hears', () => {
  assert.deepEqual((['household', 'present', 'owner'] as const).map(whoMark), ['Shared', "Whoever's there", "One person's"]);
  assert.equal(itDoes(dev({ medium: 'spoken' })), 'Hears and speaks');
  assert.equal(itDoes(dev({})), 'Shows text');
});
