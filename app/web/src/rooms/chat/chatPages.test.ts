import assert from 'node:assert/strict';
import { beforeEach, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

// chatPages.ts is bundled with the routes and the live feed replaced by stand-ins: each read of the chats takes the next answer.
const stubs: Record<string, string> = {
  '../../api/chats': `export const getChats = async (limit, project, before = null) => {
      globalThis.asked.push(before);
      const next = globalThis.answers.shift();
      if (next === undefined) throw new Error('503');
      return next;
    };`,
  '../../api/benches': `export const getClosedBenches = async () => ({ benches: [{ id: 8, title: 'Old shed' }] });`,
  '../../api/client': `export class ApiError extends Error {}`,
  '../../session/live': `export const onBenchChanged = () => () => {}; export const onResync = () => () => {};
    export const onThreadTurn = () => () => {};`,
  '../../session/session': `export const load = async () => {};`,
  '../workshop/model/benches': `export const benches = { value: [{ id: 7, title: 'Shelf' }] }; export const loadBenches = async () => {};`,
};
const built = await build({
  entryPoints: [fileURLToPath(new URL('./chatPages.ts', import.meta.url))], bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent',
  plugins: [{ name: 'stubs', setup(b) {
    b.onResolve({ filter: /.*/ }, (args) => (args.path in stubs ? { path: args.path, namespace: 'stub' } : undefined));
    b.onLoad({ filter: /.*/, namespace: 'stub' }, (args) => ({ contents: stubs[args.path], loader: 'js' }));
  } }],
});
const g = globalThis as unknown as { asked: (string | null)[]; answers: unknown[] };
const { listed, listState, moreState, nextPage, projectName, readNewest, showMore, watchAllChats } =
  (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as typeof import('./chatPages');

const page = (ids: number[], next: string | null) => ({ chats: ids.map((id) => ({ id })), next });
const ids = () => listed.value.map((c) => c.id);
const settled = () => new Promise((done) => setImmediate(done));
async function open(...answers: unknown[]) {
  g.answers = answers;
  watchAllChats();
  await settled();
}

beforeEach(() => { g.asked = []; });

test('the next page is added once each, and nothing more is read past the end', async () => {
  await open(page([5, 4], 'a'));
  g.answers = [page([4, 3], null)];
  await showMore();
  assert.deepEqual(ids(), [5, 4, 3]);
  assert.equal(nextPage.value, null);
  await showMore();
  assert.deepEqual(g.asked, [null, 'a']);
});

test('a chat that moves to the top is listed there once, and the pages already read stay', async () => {
  await open(page([5, 4], 'a'));
  g.answers = [page([3, 2], 'b')];
  await showMore();
  g.answers = [page([2, 5], 'c')];
  await readNewest();
  assert.deepEqual(ids(), [2, 5, 4, 3]);
  assert.equal(nextPage.value, 'b');
});

test('a page that fails keeps what is listed, and asking again reads the same page', async () => {
  await open(page([5, 4], 'a'));
  await showMore();
  assert.deepEqual(ids(), [5, 4]);
  assert.equal(listState.value, 'ready');
  assert.equal(moreState.value, 'failed');
  g.answers = [page([3], null)];
  await showMore();
  assert.deepEqual(ids(), [5, 4, 3]);
  assert.equal(moreState.value, 'idle');
  assert.deepEqual(g.asked, [null, 'a', 'a']);
});

test('a first read that fails is unreachable, not an empty list; a later one keeps the rows', async () => {
  await open();
  assert.equal(listState.value, 'unreachable');
  await open(page([5], null));
  await readNewest();
  assert.equal(listState.value, 'ready');
  assert.deepEqual(ids(), [5]);
});

test('a chat in a project is named for it, open or closed; a loose one for none', async () => {
  await open(page([], null));
  const name = (bench_id: number | null) => projectName({ bench_id } as Parameters<typeof projectName>[0]);
  assert.deepEqual([name(7), name(8), name(9), name(null)], ['Shelf', 'Old shed', null, null]);
});
