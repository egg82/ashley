import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { ConnectionCatalogue, SettingEntry } from '../../../api/types';
import { draftOf, entriesOf, same } from './draft.ts';
import { deviceGone, flippedAxis, INVERT_PAN, INVERT_TILT, turning, withDevice } from './turns.ts';

const camera = (entity_id: string, name: string) => ({ entity_id, name, domain: 'camera', device_class: null });
const house: ConnectionCatalogue = {
  entities: [camera('camera.a', 'Alpha'), camera('camera.b', 'Beta'), camera('camera.c', 'Gamma')],
  actions: [],
  turners: [{ device: 'dev1', name: 'Mount one' }],
  read_at: '2026-11-07T00:00:00Z',
};
const noTurners: ConnectionCatalogue = { ...house, turners: [] };

const list = (key: string, ids: string[]): SettingEntry => ({ key, ids, per_action: [] });
const per = (key: string, rows: [string, string][]): SettingEntry =>
  ({ key, ids: [], per_action: rows.map(([action, id]) => ({ action, ids: [id] })) });
const others: SettingEntry[] = [
  list('reads', ['script.a']), list('service_reads', ['script.b']), per('household_reads', [['todo.get_items', 'todo.inbox']]),
  list('consequential_entities', ['switch.x']), list('look_cameras', ['camera.a', 'camera.b']), list('ports_off', ['camera']),
];

test('only the cameras she may look through have a line, each with its device and switches', () => {
  const draft = draftOf([...others, per('camera_turns', [['camera.a', 'dev1']]), list(INVERT_TILT, ['camera.a'])]);
  const got = turning(house, draft, 'camera');
  assert.equal(got.note, null);
  assert.deepEqual(got.lines.map((l) => [l.name, l.device, l.pan, l.tilt, l.gone]),
    [['Alpha', 'dev1', false, true, false], ['Beta', '', false, false, false]]);
});

test('a house with nothing that turns says so and offers no empty picker', () => {
  const got = turning(noTurners, draftOf(others), 'camera');
  assert.match(got.note ?? '', /nothing to turn a camera with/);
  assert.deepEqual(got.lines, []);
});

test('a picked device the house does not list is shown as not there now, and survives a save', () => {
  const stored = [...others, per('camera_turns', [['camera.a', 'old']])];
  for (const offered of [house, noTurners]) {
    const [line] = turning(offered, draftOf(stored), 'camera').lines;
    assert.equal(line?.gone, true);
    assert.equal(line?.options.at(-1)?.name, 'Picked device (not there now)');
  }
  assert.deepEqual(entriesOf(flippedAxis(draftOf(stored), INVERT_PAN, 'camera.a')).slice(0, -1), stored);
});

test('while the house has not answered, a picked device is not called missing', () => {
  const got = turning(null, draftOf([...others, per('camera_turns', [['camera.a', 'dev1']])]), 'camera');
  assert.deepEqual(got.lines.map((l) => [l.id, l.gone, l.options.map((o) => o.name)]), [['camera.a', false, ['Picked device']]]);
});

test('with no camera switched on it says where to switch one on', () => {
  assert.match(turning(house, draftOf([]), 'camera').note ?? '', /Switch a camera on/);
});

test('turning edits send every other setting unchanged', () => {
  const read = [...others, per('camera_turns', [['camera.c', 'dev9']]), list(INVERT_PAN, ['camera.c'])];
  const edited = flippedAxis(flippedAxis(withDevice(draftOf(read), 'camera.a', 'dev1'), INVERT_PAN, 'camera.a'), INVERT_TILT, 'camera.a');
  assert.deepEqual(entriesOf(edited), [
    ...others,
    per('camera_turns', [['camera.c', 'dev9'], ['camera.a', 'dev1']]),
    list(INVERT_PAN, ['camera.c', 'camera.a']),
    list(INVERT_TILT, ['camera.a']),
  ]);
});

test('picking none leaves the setting out, so it is the same as never picked', () => {
  const picked = withDevice(draftOf(others), 'camera.a', 'dev1');
  const cleared = withDevice(picked, 'camera.a', '');
  assert.deepEqual(entriesOf(cleared), others);
  assert.ok(same(cleared, draftOf(others)));
});

test('only an unoffered device reads as the device being gone', () => {
  const refused = (key: string, reason: 'bad_id' | 'wrong_shape') => deviceGone({ key, reason, detail: '' } as Parameters<typeof deviceGone>[0]);
  assert.deepEqual([refused('camera_turns', 'bad_id'), refused('camera_turns', 'wrong_shape'), refused('reads', 'bad_id')], [true, false, false]);
});
