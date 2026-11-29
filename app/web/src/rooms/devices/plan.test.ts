import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { ListedDevice } from '../../api/types';
import { firstSelected, glyphOf, NO_ROOM, roomsOf } from './plan.ts';

const dev = (id: number, patch: Partial<ListedDevice> = {}): ListedDevice =>
  ({ id, name: `d${id}`, place: 'hallway', form: 'other', audience: 'present', medium: 'spoken', takes_controls: false, ...patch });

test('devices share a room when their places match, however it is written, and rooms read in alphabetical order', () => {
  const rooms = roomsOf([dev(1, { place: 'office' }), dev(2), dev(3, { place: ' Hallway ' })]);
  assert.deepEqual(rooms.map((r) => [r.name, r.devices.map((d) => d.id)]), [['hallway', [2, 3]], ['office', [1]]]);
});

test('the house and a Discord server are in no room, whatever their place or name, and that group reads last', () => {
  const rooms = roomsOf([dev(1, { form: 'house', place: 'aardvark' }), dev(2, { form: 'discord_server', place: 'hallway', name: 'house' }), dev(3, { place: 'zed' })]);
  assert.deepEqual(rooms.map((r) => r.key), ['zed', NO_ROOM]);
  assert.deepEqual(rooms[1]?.devices.map((d) => d.id), [1, 2]);
});

test('every device is drawn exactly once, and no devices draw no rooms', () => {
  const all = [dev(1), dev(2, { form: 'house' }), dev(3, { form: 'discord_server' }), dev(4, { place: 'office' })];
  assert.deepEqual(roomsOf(all).flatMap((r) => r.devices).map((d) => d.id).sort(), [1, 2, 3, 4]);
  assert.deepEqual(roomsOf([]), []);
});

test('a glyph says what a device is wired to, then whether it hears or shows', () => {
  assert.equal(glyphOf(dev(1, { form: 'house', medium: 'text' })), 'house');
  assert.equal(glyphOf(dev(1, { form: 'discord_server', medium: 'text' })), 'discord');
  assert.equal(glyphOf(dev(1, { form: 'satellite' })), 'satellite');
  assert.equal(glyphOf(dev(1, { medium: 'spoken' })), 'satellite');
  assert.equal(glyphOf(dev(1, { medium: 'text' })), 'screen');
});

test('the first device shown is one that takes controls, else the first', () => {
  assert.equal(firstSelected([dev(1), dev(2, { takes_controls: true })]), 2);
  assert.equal(firstSelected([dev(1), dev(2)]), 1);
  assert.equal(firstSelected([]), null);
});
