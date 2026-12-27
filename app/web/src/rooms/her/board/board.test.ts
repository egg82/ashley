import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { WorkItem } from '../../../api/types.ts';
import { causeLine } from './cause.ts';
import { laneName, lanes } from './lanes.ts';
import { offers, undoneWord, undoResult } from './offers.ts';

let next = 1;
function item(over: Partial<WorkItem> = {}): WorkItem {
  return { kind: 'errand', id: next++, title: 'thing', state: 'running', lane: 'doing', at: '2026-11-27T09:00:00Z', can_tap: false, can_undo: false, repeats: false, ...over };
}

test('a lane the client does not know still shows, after the known ones, under a name from its key', () => {
  const quiet = item({ lane: 'kept_quiet' as WorkItem['lane'] });
  const odd = item({ lane: 'saved_for_later' as WorkItem['lane'] });
  const shown = lanes([odd, item({ lane: 'waiting', state: 'waiting_on_you' }), quiet]);
  assert.deepEqual(shown.map((l) => l.lane), ['waiting', 'kept_quiet', 'saved_for_later']);
  assert.equal(shown[1]!.name, 'Kept quiet');
  assert.equal(shown[2]!.name, 'Saved for later');
  assert.equal(laneName(''), 'Other');
});

test('each row offers only the writes the server takes for its kind and state, each against its own id', () => {
  const undo = { kind: 'house_delete' as const, ref: 'x', within: 'automation' };
  const print = { kind: 'print_cancel' as const, ref: '101', within: null };
  const pauseAndCancel = [{ kind: 'pause', watch: 9 }, { kind: 'cancel', watch: 9 }];
  const cancel = (fired: boolean) => ({ kind: 'cancel_reminder', reminder: 4, fired });
  for (const [over, offered] of [
    [{ kind: 'proposal', id: 7, can_tap: true, conversation_id: 3 }, [{ kind: 'answer', proposal: 7 }]],
    [{ kind: 'proposal', conversation_id: 3 }, [{ kind: 'reply', here: true }]],
    [{ kind: 'proposal', conversation_id: 4 }, [{ kind: 'reply', here: false }]],
    [{ kind: 'proposal', conversation_id: null }, []],
    [{ kind: 'watch', id: 9, state: 'running' }, pauseAndCancel],
    [{ kind: 'watch', id: 9, state: 'stopped' }, pauseAndCancel],
    [{ kind: 'watch', id: 9, state: 'on_hold' }, [{ kind: 'resume', watch: 9 }, { kind: 'cancel', watch: 9 }]],
    [{ kind: 'watch', state: 'done' }, []],
    [{ kind: 'action', id: 5, undo, can_undo: true }, [{ kind: 'undo', action: 5 }]],
    [{ kind: 'action', undo, can_undo: false }, []],
    [{ kind: 'action', undo, can_undo: true, undone: { at: 'x', how: 'undoing' } }, []],
    [{ kind: 'action', id: 6, undo: print, can_undo: true }, [{ kind: 'stop', action: 6 }]],
    [{ kind: 'action', undo: print, can_undo: false }, []],
    [{ kind: 'errand' }, []],
    [{ kind: 'bench', state: 'open' }, []],
    [{ kind: 'reminder', id: 4 }, [cancel(false)]],
    [{ kind: 'reminder', id: 4, state: 'waiting_on_you', lane: 'waiting' }, [cancel(true)]],
    [{ kind: 'reminder', id: 4, state: 'stopped' }, [cancel(true)]],
    [{ kind: 'reminder', id: 4, repeats: true }, [{ kind: 'method', reminder: 4, current: null }, cancel(false)]],
    [{ kind: 'standing_errand', id: 4, repeats: true, method: 'research' }, [{ kind: 'method', reminder: 4, current: 'research' }, cancel(false)]],
    [{ kind: 'open_errand', id: 4 }, [cancel(false)]],
    [{ kind: 'open_errand', id: 4, state: 'waiting_on_you' }, [cancel(false)]],
  ] as [Partial<WorkItem>, unknown[]][]) assert.deepEqual(offers(item(over), 3), offered, JSON.stringify(over));
});

test('an undo that waits on the person, or found nothing, is never told as done', () => {
  const print = { kind: 'print_cancel' as const, ref: '101', within: null };
  assert.equal(undoneWord(item({ kind: 'action' })), null);
  assert.equal(undoneWord(item({ kind: 'action', undone: { at: 'x', how: 'undone' } })), 'Undone');
  assert.equal(undoneWord(item({ kind: 'action', undone: { at: 'x', how: 'waiting_on_you' } })), 'Undo waits on your yes');
  assert.match(undoneWord(item({ kind: 'action', undo: print, undone: { at: 'x', how: 'gone' } })) ?? '', /nothing cancelled/);
  assert.match(undoResult('waiting_on_you'), /waits on your yes/);
  assert.match(undoResult('gone'), /nothing undone/);
});

test('a cause is named by the item of its own kind and id, an errand by its errand id, else by its kind', () => {
  const watch = item({ kind: 'watch', id: 40, title: 'Watching for the pump to ship' });
  const bench = item({ kind: 'bench', id: 40, title: 'Balcony watering', state: 'open' });
  const live = item({ kind: 'open_errand', id: 62, title: 'Wake me gently', errand_id: 50 });
  const asked = item({ kind: 'errand', id: 81, title: 'Put milk on the list' });
  const all = [bench, watch, live, asked];
  for (const [kind, id, said] of [
    ['watch', 40, 'Watching for the pump to ship'], ['bench', 40, 'Balcony watering'], ['watch', 41, 'a watch'], ['reminder', 40, 'a reminder'],
    ['open_errand', 50, 'Wake me gently'], ['open_errand', 62, 'an errand'],
    ['errand', 81, 'Put milk on the list'], ['errand', 82, 'an errand you asked for'],
  ] as const) assert.equal(causeLine(item({ kind: 'action', lane: 'on_her_own', cause: { kind, id } }), all), said, `${kind} ${id}`);
  assert.match(causeLine(item({ kind: 'action', lane: 'on_her_own', cause: { kind: 'turn', id: 1 } }), [])!, /outside the household/);
  assert.equal(causeLine(item(), all), null);
});
