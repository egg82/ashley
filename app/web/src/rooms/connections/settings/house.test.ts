import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { ConnectionCatalogue } from '../../../api/types';
import { calendarLines, cameraLines, listLines, lookupLines, needLines, nameOf } from './house.ts';

const thing = (entity_id: string, name: string, device_class: string | null = null) =>
  ({ entity_id, name, domain: entity_id.split('.')[0] ?? '', device_class });
const house: ConnectionCatalogue = {
  entities: [thing('todo.shop', 'Shopping'), thing('todo.chores', 'Chores'), thing('script.where', 'Where is everyone'),
    thing('script.bed', 'Bedtime'), thing('lock.front', 'Front door'), thing('calendar.family', 'Family'), thing('calendar.work', 'Work'), thing('switch.rack', 'Server rack'), thing('light.den', 'Den'), thing('camera.porch', 'Porch'), thing('printer.1', 'Shed printer'), thing('printer.2', 'Loft printer')],
  actions: [{ name: 'script.where', domain: 'script', looks_up_only: false }, { name: 'script.bed', domain: 'script', looks_up_only: false },
    { name: 'weather.get_forecasts', domain: 'weather', looks_up_only: true }, { name: 'light.turn_on', domain: 'light', looks_up_only: false }],
  turners: [],
  read_at: '2026-11-07T00:00:00Z',
};

test('every thing the house has is a row with the stored ones on, and a stored one the house lost stays, marked missing', () => {
  const read = (rows: ReturnType<typeof listLines>) => rows.map((r) => [r.name, r.only, r.missing]);
  assert.deepEqual(read(listLines(house, ['todo.shop', 'todo.gone'])), [['Chores', false, false], ['Gone', true, true], ['Shopping', true, false]]);
  assert.deepEqual(read(calendarLines(house, ['calendar.family', 'calendar.gone'])), [['Family', true, false], ['Gone', true, true], ['Work', false, false]]);
  assert.deepEqual(read(cameraLines(house, ['printer.2', 'printer.9'], 'printer')), [['9', true, true], ['Loft printer', true, false], ['Shed printer', false, false]]);
  assert.deepEqual(needLines(house, ['switch.rack', 'lock.front', 'switch.old']).map((r) => [r.name, r.already, r.missing]),
    [['Server rack', false, false], ['Front door', true, false], ['Old', false, true]]);
});

test('scripts and look-up actions are rows by their friendly names, the house-marked one fixed, other domains left out', () => {
  const rows = lookupLines(house, { reads: ['script.where'], service: ['weather.get_forecasts'] });
  assert.deepEqual(rows.map((r) => [r.name, r.choice, r.fixed]),
    [['Bedtime', 'changes', false], ['Get forecasts', 'finds_out_trusted', true], ['Where is everyone', 'finds_out', false]]);
});

test('without an answer from the house nothing is marked missing and names come from the ids', () => {
  const rows = lookupLines(null, { reads: ['script.drive_time'], service: [] });
  assert.deepEqual(rows.map((r) => [r.name, r.missing]), [['Drive time', false]]);
  assert.equal(nameOf(null, 'todo.weekly_shopping'), 'Weekly shopping');
});
