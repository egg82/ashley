import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { ListedDevice } from '../../api/types';
import { roomsOf } from './plan.ts';

const dev = (id: number, patch: Partial<ListedDevice> = {}): ListedDevice =>
  ({ id, name: `d${id}`, place: 'hallway', form: 'other', audience: 'present', medium: 'spoken', takes_controls: false, ...patch });

test('every device is drawn exactly once, and no devices draw no rooms', () => {
  const all = [dev(1), dev(2, { form: 'house' }), dev(3, { form: 'discord_server' }), dev(4, { place: 'office' })];
  assert.deepEqual(roomsOf(all).flatMap((r) => r.devices).map((d) => d.id).sort(), [1, 2, 3, 4]);
  assert.deepEqual(roomsOf([]), []);
});
