import assert from 'node:assert/strict';
import { beforeEach, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

Object.assign(globalThis, {
  matchMedia: () => ({ matches: false, addEventListener() {}, removeEventListener() {} }),
  location: { search: '', pathname: '/chat/5', hash: '', origin: 'http://x' },
  document: { hidden: false, documentElement: { dataset: {} }, querySelector: () => null, addEventListener() {}, removeEventListener() {} },
  addEventListener() {},
  history: { pushState() {}, replaceState() {} },
});

// drop.ts is bundled with the chat store and the uploader replaced by stand-ins that record what they are asked.
const stubs: Record<string, string> = {
  './openChat': `export const summary = { value: globalThis.chat };
    export const send = async (text) => { globalThis.sent.push(text); return null; };`,
  '../workshop/model/upload': `export const uploadAll = async (bench, files) => { globalThis.uploads.push([bench, files.length]); return globalThis.outcomes; };`,
};
const built = await build({
  stdin: { contents: "export * from './drop.ts'; export { dropped } from '../her/desk/dropOnBench.ts';", resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'ts' },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent',
  plugins: [{ name: 'stubs', setup(b) {
    b.onResolve({ filter: /.*/ }, (args) => (args.path in stubs ? { path: args.path, namespace: 'stub' } : undefined));
    b.onLoad({ filter: /.*/, namespace: 'stub' }, (args) => ({ contents: stubs[args.path], loader: 'js' }));
  } }],
});
const g = globalThis as unknown as { chat: { id: number; bench_id: number | null }; sent: string[]; uploads: unknown[]; outcomes: unknown[] };
g.chat = { id: 5, bench_id: 9 };
const { dropInChat, dropped } = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as typeof import('./drop') & typeof import('../her/desk/dropOnBench');
const cat = new File(['x'], 'cat.jpg', { type: 'image/jpeg' });

beforeEach(() => {
  g.sent = [];
  g.uploads = [];
  dropped.value = { working: false, bench: null, said: null };
});

test('a file dropped on a chat with a bench goes onto that bench and the words go in the chat', async () => {
  g.outcomes = [{ ok: true, piece: 3 }];
  await dropInChat([cat]);
  assert.deepEqual(g.uploads, [[9, 1]]);
  assert.deepEqual(g.sent, ['I put this here.']);
  assert.equal(dropped.value.working, false);
  assert.equal(dropped.value.said, null);
});

test('a refused file says why and sends nothing', async () => {
  g.outcomes = [{ ok: false, why: 'too_large' }];
  await dropInChat([cat]);
  assert.deepEqual(g.sent, []);
  assert.match(dropped.value.said ?? '', /larger than a bench takes/);
});

test('a chat with no bench takes no drop here', async () => {
  g.chat.bench_id = null;
  await dropInChat([cat]);
  assert.deepEqual(g.uploads, []);
  g.chat.bench_id = 9;
});
