import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { CatalogueEntityInfo, DeviceControl } from '../../api/types';
import { actionFor, added, changed, dirty, draftOf, moved, removed } from './controlRows.ts';

const stored: DeviceControl[] = [
  { name: 'a', label: 'A', action: 'light.turn_on', entity_id: 'light.a' },
  { name: 'b', label: 'B', action: 'light.turn_off', entity_id: 'light.b' },
];
const light = { entity_id: 'light.c', name: 'Light C', domain: 'light', device_class: null } as CatalogueEntityInfo;

test('a stored list is a draft that keeps each name', () => {
  assert.deepEqual(draftOf(stored).map((r) => r.name), ['a', 'b']);
});

test('a new row has no name and toggles the light picked', () => {
  const rows = added(draftOf(stored), light);
  assert.deepEqual(rows[2], { name: null, label: 'Light C', action: 'light.toggle', entity_id: 'light.c' });
});

test('a draft is dirty when what is shown, its order or what a control does differs from what is stored', () => {
  const rows = draftOf(stored);
  assert.equal(dirty(rows, stored), false);
  assert.equal(dirty(changed(rows, 0, { label: 'Z' }), stored), true);
  assert.equal(dirty(changed(rows, 1, { action: 'light.toggle' }), stored), true);
  assert.equal(dirty(moved(rows, 0, 1), stored), true);
  assert.equal(dirty(removed(rows, 1), stored), true);
  assert.equal(dirty(added(rows, light), stored), true);
});

test('a scene can only be turned on, and a light taking over from a scene toggles', () => {
  assert.equal(actionFor('scene.night', 'light.turn_off'), 'scene.turn_on');
  assert.equal(actionFor('light.hall', 'scene.turn_on'), 'light.toggle');
  assert.equal(actionFor('light.hall', 'light.turn_off'), 'light.turn_off');
  assert.equal(actionFor('light.hall', 'light.toggle'), 'light.toggle');
});
