import assert from 'node:assert/strict';
import { test } from 'node:test';
import { beadRun } from './beadRun.ts';

/** A frame source the test steps by hand: `step(ms)` runs the one pending callback at that timestamp. */
function clock() {
  let next = 1;
  const pending = new Map<number, (ms: number) => void>();
  return {
    raf: (cb: (ms: number) => void) => { pending.set(next, cb); return next++; },
    caf: (id: number) => { pending.delete(id); },
    step(ms: number) { const [id, cb] = [...pending][0]!; pending.delete(id); cb(ms); },
    get waiting() { return pending.size; },
  };
}

test('frames run while shown and stop being requested once hidden', () => {
  const c = clock();
  const seen: number[] = [];
  const run = beadRun((ms) => seen.push(ms), c.raf, c.caf, 0);
  run.show(true);
  c.step(100);
  c.step(200);
  assert.deepEqual(seen, [100, 200]);
  run.show(false);
  assert.equal(c.waiting, 0);
});

test('showing again resumes on the same time base, with no catch-up', () => {
  const c = clock();
  const seen: number[] = [];
  const run = beadRun((ms) => seen.push(ms), c.raf, c.caf, 0);
  run.show(true);
  c.step(100);
  run.show(false);
  run.show(true);
  c.step(5000);
  assert.deepEqual(seen, [100, 5000]);
});

test('showing twice does not run two loops', () => {
  const c = clock();
  const run = beadRun(() => {}, c.raf, c.caf, 0);
  run.show(true);
  run.show(true);
  assert.equal(c.waiting, 1);
});

test('a frame closer than the gap to the last drawn one is skipped but still re-requested', () => {
  const c = clock();
  const seen: number[] = [];
  const run = beadRun((ms) => seen.push(ms), c.raf, c.caf, 30);
  run.show(true);
  c.step(100);
  c.step(116);
  c.step(133);
  assert.deepEqual(seen, [100, 133]);
  assert.equal(c.waiting, 1);
});
