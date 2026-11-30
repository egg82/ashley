import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { WorkItem } from '../../api/types';
import { KIND_WORD, STATE_WORD, waiting, where } from './workRows.ts';

const item = (kind: WorkItem['kind'], state: WorkItem['state'], id = 7): WorkItem => ({ kind, id, title: 't', state, lane: 'doing', can_tap: false, can_undo: false, repeats: false, at: '2026-11-13T10:00:00Z' });

test('a bench links into the workshop room; every other kind but an errand is read on the board and has no link', () => {
  assert.deepEqual(where(item('bench', 'open', 12)), { link: '/workshop/12' });
  for (const kind of ['standing_errand', 'reminder', 'action'] as const) assert.equal(where(item(kind, 'running')), null, kind);
});

test('an errand opens its card: a one-shot one by its own id, an open-ended one by its first check', () => {
  assert.deepEqual(where(item('errand', 'done', 9)), { part: 'errand', ref: 'errand:9' });
  assert.deepEqual(where({ ...item('open_errand', 'running', 44), errand_id: 41 }), { part: 'errand', ref: 'open_errand:41' });
  assert.equal(where(item('open_errand', 'running', 44)), null, 'an open errand the server named no first check for opens nothing');
});

test('every state and kind the server can send has a word, and the words differ', () => {
  const states = Object.keys(STATE_WORD);
  assert.deepEqual(states.sort(), ['done', 'on_hold', 'open', 'running', 'stopped', 'waiting_on_you']);
  assert.equal(new Set(Object.values(STATE_WORD)).size, states.length);
  assert.equal(STATE_WORD.waiting_on_you, 'Waiting on you');
  assert.deepEqual(Object.keys(KIND_WORD).sort(), ['action', 'bench', 'errand', 'kept_quiet', 'open_errand', 'proposal', 'reminder', 'satellite_host', 'signin_waiting', 'standing_errand', 'watch']);
  assert.equal(new Set(Object.values(KIND_WORD)).size, 11);
});

test('only items waiting on the person count as waiting', () => {
  const rows = [item('bench', 'waiting_on_you'), item('errand', 'running'), item('open_errand', 'waiting_on_you'), item('errand', 'done')];
  assert.equal(waiting(rows), 2);
  assert.equal(waiting([]), 0);
});
