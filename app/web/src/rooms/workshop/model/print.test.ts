import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { PrintShown } from '../../../api/prints';
import { FAILED_MS, watchPrint } from './print.ts';

const shown = (state: PrintShown['state'], again_ms: number): PrintShown =>
  ({ state, print_name: null, printer_name: null, printer: null, ended_at: null, again_ms });

async function run(answers: (PrintShown | null | Error)[]) {
  const stop = new AbortController();
  const seen: PrintShown['state'][] = [];
  const waits: number[] = [];
  let reads = 0;
  await watchPrint(async () => {
    const next = answers[reads++];
    if (next instanceof Error) throw next;
    return next ?? null;
  }, (s) => seen.push(s.state), async (ms) => {
    waits.push(ms);
    if (reads === answers.length) stop.abort();
  }, stop.signal);
  return { seen, waits, reads };
}

test('asks again after each answer, and after its own wait when the request failed, until the print has ended', async () => {
  const got = await run([shown('queued', 10), new Error('offline'), shown('printing', 15), shown('finished', 0), shown('printing', 15)]);
  assert.deepEqual(got.seen, ['queued', 'unreachable', 'printing', 'finished']);
  assert.deepEqual(got.waits, [10, FAILED_MS, 15]);
  assert.equal(got.reads, 4);
});

test('a piece that is not there is not found, and is not asked for again', async () => {
  const got = await run([null, shown('printing', 15)]);
  assert.deepEqual(got.seen, ['not_found']);
  assert.equal(got.reads, 1);
});
