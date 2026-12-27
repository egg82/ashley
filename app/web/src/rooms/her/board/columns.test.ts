import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { WorkItem } from '../../../api/types.ts';
import { columns } from './columns.ts';

let next = 1;
function item(over: Partial<WorkItem> = {}): WorkItem {
  return { kind: 'errand', id: next++, title: 'thing', state: 'running', lane: 'doing', at: '2026-11-27T09:00:00Z', can_tap: false, can_undo: false, repeats: false, ...over };
}

test('a lane the client does not know still shows, last on the right, under a name from its key', () => {
  const c = columns([item({ lane: 'later_on' as WorkItem['lane'] })], false);
  assert.deepEqual(c.right.map((l) => [l.lane, l.name]), [['later_on', 'Later on']]);
});
