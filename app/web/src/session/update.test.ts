import assert from 'node:assert/strict';
import { test } from 'node:test';
import { BACKOFF_MS, counted, decide, QUIET_MS, type Facts } from './update.ts';

const quiet: Facts = { booted: 'aaa', served: 'bbb', tries: {}, now: 1e9, idleMs: QUIET_MS + 1, interacted: true, held: false, feedOpen: false };

test('a page reloads only for a newer build: not the same one, not before an answer, never in dev', () => {
  assert.equal(decide(quiet), 'reload');
  for (const same of [{ served: 'aaa' }, { served: null }, { booted: null }, { booted: 'dev' }, { served: 'dev' }]) {
    assert.equal(decide({ ...quiet, ...same }), 'current', JSON.stringify(same));
  }
  assert.equal(decide({ ...quiet, served: 'ccc', tries: counted({}, 'bbb', quiet.now) }), 'reload', 'tries belong to their build');
});

test('a page being used, or holding something, is not reloaded; one never touched reloads at once', () => {
  for (const busy of [{ held: true }, { idleMs: QUIET_MS - 1 }, { feedOpen: true }, { feedOpen: true, interacted: false }]) {
    assert.equal(decide({ ...quiet, ...busy }), 'wait', JSON.stringify(busy));
  }
  assert.equal(decide({ ...quiet, idleMs: 0, interacted: false }), 'reload');
});

test('a build reloaded for and still served old backs off, then tries again, then gives up', () => {
  let tries = counted({}, 'bbb', quiet.now);
  assert.equal(decide({ ...quiet, tries, now: quiet.now + BACKOFF_MS[0]! - 1 }), 'backoff');
  assert.equal(decide({ ...quiet, tries, now: quiet.now + BACKOFF_MS[0]! }), 'reload');
  tries = counted(tries, 'bbb', quiet.now);
  assert.equal(decide({ ...quiet, tries, now: quiet.now + BACKOFF_MS[1]! - 1 }), 'backoff');
  tries = counted(tries, 'bbb', quiet.now);
  assert.equal(decide({ ...quiet, tries, now: quiet.now + 1e12 }), 'gave-up');
});
