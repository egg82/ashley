import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';
import type * as Remember from './remember.ts';

// remember.ts reaches the api, the session and her state; each is a stand-in, and the api writes what it was asked to
// `globalThis.posted` and answers (or refuses) as `globalThis.answer` says. The point is that the Remember tap posts the
// line to `POST /api/memory/remembered`'s client call and the outcome is told in words for that line.
const stubs: Record<string, string> = {
  '../../api/client': `export class ApiError extends Error { constructor(status) { super('x'); this.status = status; } }
    export const rememberTurn = async (body) => { globalThis.posted.push(body); const a = globalThis.answer; if (a instanceof Error) throw a; return a; };`,
  '../../session/session': `export const load = async () => {};`,
  '../../shell/her/state': `export const herRemembered = () => {}; export const herRemembering = () => {};`,
};
const built = await build({
  entryPoints: [fileURLToPath(new URL('./remember.ts', import.meta.url))], bundle: true, write: false, format: 'esm',
  platform: 'node', logLevel: 'silent',
  plugins: [{ name: 'stubs', setup(b) {
    b.onResolve({ filter: /.*/ }, (args) => (args.path in stubs ? { path: args.path, namespace: 'stub' } : undefined));
    b.onLoad({ filter: /.*/, namespace: 'stub' }, (args) => ({ contents: stubs[args.path], loader: 'js',
      resolveDir: fileURLToPath(new URL('../../..', import.meta.url)) }));
  } }],
});
const remember = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as typeof Remember;
const g = globalThis as { posted?: unknown[]; answer?: unknown };
const posted = (g.posted = []);

test('the Remember tap posts the line and says what was remembered, beside that line', async () => {
  g.answer = { facts: [{}, {}], unseen: 0, ended: 0 };
  await remember.keep(5, 11);
  assert.deepEqual(posted, [{ conversation_id: 5, turn_id: 11 }]);
  assert.deepEqual(remember.outcomes.value.get(11), { text: 'Remembered 2 facts', failed: false });
  assert.equal(remember.outcomes.value.get(12), undefined);
  assert.equal(remember.canKeep(11), true);
});

test('nothing new, and a refusal, are told in their own words, and leaving the room clears them', async () => {
  g.answer = { facts: [], unseen: 0, ended: 0 };
  await remember.keep(5, 12);
  assert.deepEqual(remember.outcomes.value.get(12), { text: 'Nothing new to remember', failed: false });
  g.answer = new Error('offline');
  await remember.keep(5, 13);
  assert.equal(remember.outcomes.value.get(13)?.failed, true);
  remember.keptReset();
  assert.equal(remember.outcomes.value.size, 0);
});
