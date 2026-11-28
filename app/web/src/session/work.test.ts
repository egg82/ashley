import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';
import type * as Work from './work.ts';

// work.ts reaches the api, the live feed and the session; each is a stand-in. The api answers `globalThis.rows` or throws
// `globalThis.fail`, counting its reads in `globalThis.reads`; the feed's three cues are kept in `globalThis.cues`.
const stubs: Record<string, string> = {
  '../api/client': `globalThis.ApiError ??= class extends Error { constructor(status) { super('x'); this.status = status; } };
    export const ApiError = globalThis.ApiError;
    export const getWork = async () => { globalThis.reads++; if (globalThis.fail) throw globalThis.fail; return { entries: globalThis.rows }; };`,
  './live': `const on = (name) => (fn) => { globalThis.cues[name] = fn; return () => { delete globalThis.cues[name]; }; };
    export const onThreadTurn = on('turn'); export const onBenchChanged = on('bench'); export const onResync = on('resync');`,
  './session': 'export const load = async () => { globalThis.reloaded++; };',
};
const resolveDir = fileURLToPath(new URL('../..', import.meta.url));
async function load(): Promise<typeof Work> {
  const built = await build({
    entryPoints: [fileURLToPath(new URL('./work.ts', import.meta.url))], bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent',
    plugins: [{ name: 'stubs', setup(b) {
      b.onResolve({ filter: /.*/ }, (args) => (args.path in stubs ? { path: args.path, namespace: 'stub' } : undefined));
      b.onLoad({ filter: /.*/, namespace: 'stub' }, (args) => ({ contents: stubs[args.path], loader: 'js', resolveDir }));
    } }],
  });
  return import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`) as Promise<typeof Work>;
}

const g = globalThis as unknown as { rows: unknown[]; fail: unknown; reads: number; reloaded: number; cues: Record<string, () => void>; ApiError: new (status: number) => Error };
const row = (lane: string, state = 'open') => ({ kind: 'errand', id: 1, title: 't', state, lane });
function reset(rows: unknown[] = []): void {
  g.rows = rows; g.fail = undefined; g.reads = 0; g.reloaded = 0; g.cues = {};
}

test('waitingOn counts the rows in the waiting lane, not the other lanes or the waiting_on_you state alone', async () => {
  reset([row('waiting', 'waiting_on_you'), row('waiting', 'waiting_on_you'), row('doing', 'waiting_on_you'), row('on_her_own'), row('would_like')]);
  const { loadWork, waitingOn } = await load();
  assert.equal(waitingOn.value, 0);
  await loadWork();
  assert.equal(waitingOn.value, 2);
  g.rows = [];
  await loadWork();
  assert.equal(waitingOn.value, 0);
});

test('the list is read now and again on a thread turn, a bench change and a resync, and each stop unsubscribes', async () => {
  reset([row('waiting')]);
  const { watchWork, work } = await load();
  const stop = watchWork();
  assert.equal(g.reads, 1);
  assert.deepEqual(Object.keys(g.cues).sort(), ['bench', 'resync', 'turn']);
  for (const cue of ['turn', 'bench', 'resync']) g.cues[cue]!();
  await new Promise((r) => setTimeout(r));
  assert.equal(g.reads, 4);
  assert.equal(work.value.length, 1);
  stop();
  assert.deepEqual(Object.keys(g.cues), []);
});

test('a failed read keeps the last rows and says whether it was unreachable or failed; a 401 reloads the session', async () => {
  reset([row('waiting')]);
  const { loadWork, work, workState, waitingOn } = await load();
  await loadWork();
  g.fail = new g.ApiError(503);
  await loadWork();
  assert.equal(workState.value, 'unreachable');
  assert.equal(work.value.length, 1);
  assert.equal(waitingOn.value, 1);
  g.fail = new g.ApiError(500);
  await loadWork();
  assert.equal(workState.value, 'failed');
  g.fail = new g.ApiError(401);
  await loadWork();
  assert.equal(g.reloaded, 1);
});
