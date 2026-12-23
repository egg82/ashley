import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { CameraShown } from '../../../api/cameras';
import { FAILED_MS, watchCamera } from './camera.ts';

const shown = (state: CameraShown['state'], again_ms: number): CameraShown => ({ state, ice_servers: [], again_ms });

async function run(answers: (CameraShown | null | Error)[]) {
  const stop = new AbortController();
  const seen: CameraShown['state'][] = [];
  const waits: number[] = [];
  let reads = 0;
  await watchCamera(async () => {
    const next = answers[reads++];
    if (next instanceof Error) throw next;
    return next ?? null;
  }, (s) => seen.push(s.state), async (ms) => {
    waits.push(ms);
    if (reads === answers.length) stop.abort();
  }, stop.signal);
  return { seen, waits, reads };
}

test('asks again after each answer, and after its own wait when the request failed', async () => {
  const got = await run([shown('still', 10), new Error('offline'), shown('live', 15)]);
  assert.deepEqual(got.seen, ['still', 'unreachable', 'live']);
  assert.deepEqual(got.waits, [10, FAILED_MS, 15]);
});

test('a piece that is not there is gone, and is not asked for again', async () => {
  const got = await run([null, shown('live', 15)]);
  assert.deepEqual(got.seen, ['gone']);
  assert.equal(got.reads, 1);
});
