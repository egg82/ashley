import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { WorkItem } from '../../../api/types.ts';
import { columns } from './columns.ts';

let next = 1;
function item(over: Partial<WorkItem> = {}): WorkItem {
  return { kind: 'errand', id: next++, title: 'thing', state: 'running', lane: 'doing', at: '2026-11-27T09:00:00Z', can_tap: false, can_undo: false, repeats: false, ...over };
}

const names = (lanes: { lane: string }[]) => lanes.map((l) => l.lane);

test('the full board puts what waits on the person and her own work left, and the rest right', () => {
  const items = [
    item({ kind: 'proposal', lane: 'waiting', state: 'waiting_on_you' }),
    item({ lane: 'doing' }),
    item({ kind: 'action', lane: 'on_her_own', state: 'done' }),
    item({ lane: 'would_like' }),
    item({ lane: 'done_untold', state: 'done' }),
    item({ lane: 'kept_quiet' as WorkItem['lane'], state: 'done' }),
  ];
  const c = columns(items, false);
  assert.deepEqual(names(c.left), ['waiting', 'doing', 'on_her_own', 'would_like']);
  assert.equal(c.left[3]!.name, 'Would like to');
  assert.deepEqual(names(c.right), ['done_untold', 'kept_quiet']);
});

test('reminders and setup items have their own sections wherever their lane puts them', () => {
  const items = [
    item({ kind: 'reminder', lane: 'waiting', state: 'waiting_on_you' }),
    item({ kind: 'standing_errand', lane: 'doing' }),
    item({ kind: 'signin_waiting', lane: 'waiting', state: 'waiting_on_you' }),
    item({ kind: 'proposal', lane: 'waiting', state: 'waiting_on_you' }),
  ];
  const c = columns(items, false);
  assert.deepEqual(names(c.left), ['waiting']);
  assert.deepEqual(names(c.right), ['reminders', 'needs']);
  assert.equal(c.right[0]!.items.length, 2);
});

test('the short list is the waiting and doing lanes, one to a side', () => {
  const items = [item({ lane: 'waiting', kind: 'proposal' }), item({ lane: 'doing' }), item({ lane: 'on_her_own', kind: 'action' }), item({ lane: 'done_untold' })];
  const c = columns(items, true);
  assert.deepEqual(names(c.left), ['waiting']);
  assert.deepEqual(names(c.right), ['doing']);
});

test('a lane the client does not know still shows, last on the right, under a name from its key', () => {
  const c = columns([item({ lane: 'later_on' as WorkItem['lane'] })], false);
  assert.deepEqual(c.right.map((l) => [l.lane, l.name]), [['later_on', 'Later on']]);
});
