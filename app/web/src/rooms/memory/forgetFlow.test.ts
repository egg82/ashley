import assert from 'node:assert/strict';
import { test } from 'node:test';
import { forgetFlow } from './forgetFlow.ts';

const flow = () => {
  const calls = { n: 0 };
  return { calls, f: forgetFlow(async () => { calls.n += 1; return 'ok'; }) };
};

test('confirming without being asked deletes nothing', async () => {
  const { calls, f } = flow();
  await f.confirm();
  assert.equal(calls.n, 0);
});

test('asking and then keeping deletes nothing, and asking and confirming deletes once', async () => {
  const { calls, f } = flow();
  f.ask();
  f.keep();
  await f.confirm();
  assert.equal(calls.n, 0);
  f.ask();
  assert.equal(f.step.value, 'asking');
  await f.confirm();
  assert.equal(calls.n, 1);
  assert.equal(f.step.value, 'idle');
  await f.confirm();
  assert.equal(calls.n, 1);
});

test('a forget that failed says so and can be asked again', async () => {
  const f = forgetFlow(async () => 'unreachable');
  f.ask();
  await f.confirm();
  assert.equal(f.failed.value, true);
  assert.equal(f.step.value, 'idle');
});
