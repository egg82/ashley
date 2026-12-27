import assert from 'node:assert/strict';
import test from 'node:test';
import { doneNow, tick, type Answer, type Mark } from './checklist.ts';

const item = (id: number, done = false, group?: string) => ({ id, text: `item ${id}`, done, group });

test('a mark shows over the body until the body has been changed by its command', () => {
  assert.equal(doneNow(item(1), undefined, 5), false);
  assert.equal(doneNow(item(1), { phase: 'sending', want: true }, 5), true);
  assert.equal(doneNow(item(1), { phase: 'sent', want: true, seq: 6 }, 5), true);
  assert.equal(doneNow(item(1), { phase: 'sent', want: true, seq: 6 }, 6), false);
  assert.equal(doneNow(item(1), { phase: 'refused', want: true, why: 'failed' }, 5), false);
});

/** One item's mark, and a server that answers when told to. */
function rig() {
  let mark: Mark | undefined;
  const sent: boolean[] = [];
  const waiting: ((a: Answer) => void)[] = [];
  const marks = { get: () => mark, set: (m: Mark | undefined) => { mark = m; } };
  const send = (done: boolean) => { sent.push(done); return new Promise<Answer>((r) => waiting.push(r)); };
  const answer = async (a: Answer) => { waiting.shift()!(a); await Promise.resolve(); };
  return { sent, answer, press: (done: boolean) => tick(marks, done, 5, send), mark: () => mark };
}

test('a refused tick is kept with why, and can be asked again', async () => {
  const r = rig();
  const first = r.press(true);
  await r.answer({ why: 'unreachable' });
  await first;
  assert.deepEqual(r.mark(), { phase: 'refused', want: true, why: 'unreachable' });
  const again = r.press(true);
  await r.answer({ seq: 8 });
  await again;
  assert.deepEqual(r.mark(), { phase: 'sent', want: true, seq: 8 });
});

test('a second press while one is in flight waits for it, then sends what was wanted last', async () => {
  const r = rig();
  const first = r.press(true);
  void r.press(false);
  assert.deepEqual(r.sent, [true]);
  assert.equal(r.mark()?.want, false);
  await r.answer({ seq: 8 });
  assert.deepEqual(r.sent, [true, false]);
  await r.answer({ seq: 9 });
  await first;
  assert.deepEqual(r.mark(), { phase: 'sent', want: false, seq: 9 });
});

test('presses that come back to what was sent send nothing more', async () => {
  const r = rig();
  const first = r.press(true);
  void r.press(false);
  void r.press(true);
  await r.answer({ seq: 8 });
  await first;
  assert.deepEqual(r.sent, [true]);
});
