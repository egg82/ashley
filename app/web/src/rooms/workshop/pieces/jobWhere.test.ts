import assert from 'node:assert/strict';
import { test } from 'node:test';
import { showsSession, whereOf } from './jobWhere.ts';

test('her sandbox is named as the place, and an estimate left out is not a number', () => {
  assert.deepEqual(whereOf({ machine: null, placed_by: 'sandbox', why: null, estimate_minutes: null }),
    { where: 'Her own sandbox', rule: null, why: null, time: 'No estimate' });
});

test('a card shows a session only for a Claude Code job that is running or blocked, and never in a photograph', () => {
  const job = { job: 7, worker: 'claude_code', state: 'running' };
  assert.equal(showsSession(job, false), true);
  assert.equal(showsSession({ ...job, state: 'blocked' }, false), true);
  for (const state of ['due', 'waiting', 'starting', 'done', 'failed', 'timed_out', 'cancelled']) assert.equal(showsSession({ ...job, state }, false), false, state);
  assert.equal(showsSession({ ...job, worker: 'agent' }, false), false);
  assert.equal(showsSession({ ...job, job: null }, false), false);
  assert.equal(showsSession(job, true), false);
});
