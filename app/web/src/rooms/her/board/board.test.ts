import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { WorkItem } from '../../../api/types.ts';
import { causeLine } from './cause.ts';
import { laneName, lanes } from './lanes.ts';
import { offers, undoneWord, undoResult, whyNot } from './offers.ts';

let next = 1;
function item(over: Partial<WorkItem> = {}): WorkItem {
  return { kind: 'errand', id: next++, title: 'thing', state: 'running', lane: 'doing', at: '2026-11-27T09:00:00Z', can_tap: false, can_undo: false, repeats: false, ...over };
}

test('lanes come in reading order, what waits on the person first, and empty lanes are left out', () => {
  const items = [
    item({ lane: 'done_untold', state: 'done' }),
    item({ lane: 'on_her_own', kind: 'action', state: 'done' }),
    item({ lane: 'doing' }),
    item({ lane: 'waiting', state: 'waiting_on_you' }),
  ];
  assert.deepEqual(lanes(items).map((l) => l.lane), ['waiting', 'doing', 'on_her_own', 'done_untold']);
  assert.deepEqual(lanes(items).map((l) => l.name), ['Waiting on you', "She's doing", 'On her own', 'Done, not yet told']);
  assert.deepEqual(lanes([]), []);
});

test('a lane filter keeps only those lanes, in reading order, and no filter keeps all', () => {
  const items = [
    item({ lane: 'on_her_own', kind: 'action', state: 'done' }),
    item({ lane: 'doing' }),
    item({ lane: 'waiting', state: 'waiting_on_you' }),
    item({ lane: 'kept_quiet' as WorkItem['lane'] }),
  ];
  assert.deepEqual(lanes(items, ['doing', 'waiting']).map((l) => l.lane), ['waiting', 'doing']);
  assert.deepEqual(lanes(items, ['kept_quiet']).map((l) => l.lane), ['kept_quiet']);
  assert.deepEqual(lanes(items, []), []);
  assert.equal(lanes(items).length, 4);
});

test('within a lane the server\'s order is kept', () => {
  const a = item({ title: 'a' });
  const b = item({ title: 'b' });
  const c = item({ title: 'c' });
  assert.deepEqual(lanes([b, a, c])[0]!.items.map((i) => i.title), ['b', 'a', 'c']);
});

test('a lane the client does not know still shows, after the known ones, under a name from its key', () => {
  const quiet = item({ lane: 'kept_quiet' as WorkItem['lane'] });
  const odd = item({ lane: 'saved_for_later' as WorkItem['lane'] });
  const shown = lanes([odd, item({ lane: 'waiting', state: 'waiting_on_you' }), quiet]);
  assert.deepEqual(shown.map((l) => l.lane), ['waiting', 'kept_quiet', 'saved_for_later']);
  assert.equal(shown[1]!.name, 'Kept quiet');
  assert.equal(shown[2]!.name, 'Saved for later');
  assert.equal(laneName(''), 'Other');
});

test('a tappable proposal offers the tap; any other proposal a reply where it was made', () => {
  assert.deepEqual(offers(item({ kind: 'proposal', id: 7, can_tap: true, conversation_id: 3 }), 3), [{ kind: 'answer', proposal: 7 }]);
  assert.deepEqual(offers(item({ kind: 'proposal', conversation_id: 3 }), 3), [{ kind: 'reply', here: true }]);
  assert.deepEqual(offers(item({ kind: 'proposal', conversation_id: 4 }), 3), [{ kind: 'reply', here: false }]);
  assert.deepEqual(offers(item({ kind: 'proposal', conversation_id: null }), 3), []);
});

test('a running or stopped watch offers Pause and Cancel, an on-hold one Resume and Cancel, a finished one nothing', () => {
  const pauseAndCancel = [{ kind: 'pause', watch: 9 }, { kind: 'cancel', watch: 9 }];
  assert.deepEqual(offers(item({ kind: 'watch', id: 9, state: 'running' }), null), pauseAndCancel);
  assert.deepEqual(offers(item({ kind: 'watch', id: 9, state: 'stopped' }), null), pauseAndCancel);
  assert.deepEqual(offers(item({ kind: 'watch', id: 9, state: 'on_hold' }), null), [{ kind: 'resume', watch: 9 }, { kind: 'cancel', watch: 9 }]);
  assert.deepEqual(offers(item({ kind: 'watch', state: 'done' }), null), []);
});

test('an action offers Undo only while the server says it can be undone and it was not', () => {
  const undo = { kind: 'house_delete' as const, ref: 'x', within: 'automation' };
  assert.deepEqual(offers(item({ kind: 'action', id: 5, undo, can_undo: true }), null), [{ kind: 'undo', action: 5 }]);
  assert.deepEqual(offers(item({ kind: 'action', undo, can_undo: false }), null), []);
  assert.deepEqual(offers(item({ kind: 'action', undo, can_undo: true, undone: { at: 'x', how: 'undoing' } }), null), []);
  assert.deepEqual(offers(item({ kind: 'errand' }), null), []);
  assert.deepEqual(offers(item({ kind: 'bench', state: 'open' }), null), []);
});

test('a print she queued offers Cancel while it can be taken back, and reads as cancelled after', () => {
  const undo = { kind: 'print_cancel' as const, ref: '101', within: null };
  assert.deepEqual(offers(item({ kind: 'action', id: 6, undo, can_undo: true }), null), [{ kind: 'stop', action: 6 }]);
  assert.deepEqual(offers(item({ kind: 'action', undo, can_undo: false }), null), []);
  assert.equal(undoneWord(item({ kind: 'action', undo, undone: { at: 'x', how: 'undone' } })), 'Cancelled');
  assert.match(undoneWord(item({ kind: 'action', undo, undone: { at: 'x', how: 'gone' } })) ?? '', /Already started/);
  assert.equal(undoResult('undone', true), 'Cancelled');
  assert.equal(undoResult('undone'), 'Undone');
});

test('a reminder offers Cancel while it is still to fire and Dismiss once it fired and did not reach the person', () => {
  assert.deepEqual(offers(item({ kind: 'reminder', id: 4, state: 'running' }), null), [{ kind: 'cancel_reminder', reminder: 4, fired: false }]);
  assert.deepEqual(offers(item({ kind: 'reminder', id: 4, state: 'waiting_on_you', lane: 'waiting' }), null), [{ kind: 'cancel_reminder', reminder: 4, fired: true }]);
  assert.deepEqual(offers(item({ kind: 'reminder', id: 4, state: 'stopped' }), null), [{ kind: 'cancel_reminder', reminder: 4, fired: true }]);
});

test('a repeating reminder or standing errand also offers its method (Make errand, or change it); a once-only reminder does not', () => {
  const cancel = { kind: 'cancel_reminder', reminder: 4, fired: false };
  assert.deepEqual(offers(item({ kind: 'reminder', id: 4, repeats: true }), null), [{ kind: 'method', reminder: 4, current: null }, cancel]);
  assert.deepEqual(offers(item({ kind: 'standing_errand', id: 4, repeats: true, method: 'research' }), null), [{ kind: 'method', reminder: 4, current: 'research' }, cancel]);
  assert.deepEqual(offers(item({ kind: 'reminder', id: 4 }), null), [cancel]);
});

test('reminders sit in the lanes by state: a pending one under what she is doing, a fired one that did not arrive under what waits on the person', () => {
  const pending = item({ kind: 'reminder', title: 'Call the vet' });
  const fired = item({ kind: 'reminder', title: 'Pick up the parcel', state: 'waiting_on_you', lane: 'waiting' });
  const shown = lanes([pending, fired]);
  assert.deepEqual(shown.map((l) => [l.lane, l.items.map((i) => i.title)]), [['waiting', ['Pick up the parcel']], ['doing', ['Call the vet']]]);
});

test('a taken Undo reads how it stands, and a delete sent to a proposal says it waits on the person', () => {
  assert.equal(undoneWord(item({ kind: 'action' })), null);
  assert.equal(undoneWord(item({ kind: 'action', undone: { at: 'x', how: 'undone' } })), 'Undone');
  assert.equal(undoneWord(item({ kind: 'action', undone: { at: 'x', how: 'waiting_on_you' } })), 'Undo waits on your yes');
  assert.match(undoResult('waiting_on_you'), /waits on your yes/);
  assert.match(undoResult('gone'), /Already gone/);
});

test('a refusal names its reason; anything unreached says so', () => {
  assert.equal(whyNot(409, 'already_undone'), 'Already undone.');
  assert.equal(whyNot(409, 'refused'), "She couldn't undo it.");
  assert.match(whyNot(409, 'something_new'), /didn't work/);
  assert.match(whyNot(undefined, undefined), /Couldn't reach her/);
  assert.match(whyNot(503, 'unavailable'), /Couldn't reach her/);
});

test('a cause is named by the item it points at when that is on the board, else by its kind', () => {
  const watch = item({ kind: 'watch', id: 40, title: 'Watching for the pump to ship' });
  const bench = item({ kind: 'bench', id: 40, title: 'Balcony watering', state: 'open' });
  const did = (cause: NonNullable<WorkItem['cause']>) => item({ kind: 'action', lane: 'on_her_own', cause });
  assert.equal(causeLine(did({ kind: 'watch', id: 40 }), [bench, watch]), 'Watching for the pump to ship');
  assert.equal(causeLine(did({ kind: 'bench', id: 40 }), [watch, bench]), 'Balcony watering');
  assert.equal(causeLine(did({ kind: 'watch', id: 41 }), [watch]), 'a watch');
  assert.equal(causeLine(did({ kind: 'reminder', id: 40 }), [watch]), 'a reminder', 'a reminder id is not a watch id');
  assert.match(causeLine(did({ kind: 'turn', id: 1 }), [])!, /outside the household/);
  assert.equal(causeLine(item(), [watch]), null);
});

test('an open errand offers Cancel, which takes its live check', () => {
  assert.deepEqual(offers(item({ kind: 'open_errand', id: 62, state: 'running' }), null), [{ kind: 'cancel_reminder', reminder: 62, fired: false }]);
  assert.deepEqual(offers(item({ kind: 'open_errand', id: 62, state: 'waiting_on_you' }), null), [{ kind: 'cancel_reminder', reminder: 62, fired: false }]);
});

test('an action names its errand by the errand id, whichever check is live', () => {
  const live = item({ kind: 'open_errand', id: 62, title: 'Wake me gently', errand_id: 50 });
  const did = (id: number) => item({ kind: 'action', lane: 'on_her_own', cause: { kind: 'open_errand', id } });
  assert.equal(causeLine(did(50), [live]), 'Wake me gently');
  assert.equal(causeLine(did(62), [live]), 'an errand', 'a check id is not an errand id');
});

test('a change a one-shot errand made names that errand by its own id', () => {
  const asked = item({ kind: 'errand', id: 81, title: 'Put milk on the list' });
  const did = (id: number) => item({ kind: 'action', lane: 'on_her_own', cause: { kind: 'errand', id } });
  assert.equal(causeLine(did(81), [asked]), 'Put milk on the list');
  assert.equal(causeLine(did(82), [asked]), 'an errand you asked for');
});

test('a Set up row offers a way to the area that holds its action, and no other kind does', () => {
  const signin = item({ kind: 'signin_waiting', state: 'waiting_on_you', lane: 'waiting', target_id: 'ab12cd34ef56' });
  const host = item({ kind: 'satellite_host', state: 'waiting_on_you', lane: 'waiting', target_id: '9' });
  assert.deepEqual(offers(signin, null), [{ kind: 'open', path: '/settings/household', act: 'Let in' }]);
  assert.deepEqual(offers(host, null), [{ kind: 'open', path: '/settings/devices', act: 'Set host' }]);
});
