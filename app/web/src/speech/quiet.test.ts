import assert from 'node:assert/strict';
import { test } from 'node:test';
import { Quiet, type QuietTuning } from './quiet.ts';

const RATE = 16000;
const TUNING: QuietTuning = { speechMs: 300, silenceMs: 700, threshold: 0.02 };
const BLOCK = 128;

function block(loud: boolean): Float32Array {
  return new Float32Array(BLOCK).fill(loud ? 0.1 : 0.001);
}

/** Feeds `ms` of loud or quiet samples in 128-sample blocks; answers whether the detector fired at any point. */
function feed(q: Quiet, loud: boolean, ms: number): boolean {
  let fired = false;
  for (let n = 0; n < (ms / 1000) * RATE; n += BLOCK) fired = q.push(block(loud)) || fired;
  return fired;
}

test('the microphone closes after speech and then enough quiet, and at nothing else', () => {
  // Each step is loud or quiet, for so many ms, and whether the utterance has ended by its end.
  const heard: Record<string, [boolean, number, boolean][]> = {
    'speech, then quiet': [[true, 1000, false], [false, 600, false], [false, 200, true]],
    'quiet alone': [[false, 20000, false]],
    'a noise shorter than speechMs': [[true, 200, false], [false, 5000, false]],
    'a pause shorter than silenceMs, which starts the count again': [[true, 500, false], [false, 600, false], [true, 100, false], [false, 600, false], [false, 200, true]],
  };
  for (const [name, steps] of Object.entries(heard)) {
    const q = new Quiet(TUNING, RATE);
    for (const [loud, ms, ended] of steps) assert.equal(feed(q, loud, ms), ended, `${name}: ${ms} ms`);
  }
  const whole = new Quiet(TUNING, RATE);
  whole.push(new Float32Array(RATE).fill(0.1));
  assert.equal(whole.push(new Float32Array(RATE)), true, 'blocks of a whole second');
});
