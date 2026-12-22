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

// drop.ts is bundled with the chat store and the chat's file route replaced by stand-ins that record what they are asked.
const stubs: Record<string, string> = {
  './openChat': `export const summary = { value: globalThis.chat };
    export const refresh = async () => { globalThis.refreshes += 1; };
    export const send = async (text) => { globalThis.sent.push(text); return null; };`,
  '../../api/chats': `export const dropFile = async (chat, file) => { globalThis.uploads.push([chat, file.name]); return globalThis.answers.shift(); };`,
};
const built = await build({
  stdin: { contents: "export * from './drop.ts'; export { dropped } from '../her/desk/dropOnBench.ts';", resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'ts' },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent',
  plugins: [{ name: 'stubs', setup(b) {
    b.onResolve({ filter: /.*/ }, (args) => (args.path in stubs ? { path: args.path, namespace: 'stub' } : undefined));
    b.onLoad({ filter: /.*/, namespace: 'stub' }, (args) => ({ contents: stubs[args.path], loader: 'js' }));
  } }],
});
const g = globalThis as unknown as { chat: { id: number; bench_id: number | null }; sent: string[]; uploads: unknown[]; answers: unknown[]; refreshes: number };
g.chat = { id: 5, bench_id: 9 };
const { dropInChat, dropped } = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as typeof import('./drop') & typeof import('../her/desk/dropOnBench');
const cat = new File(['x'], 'cat.jpg', { type: 'image/jpeg' });

const kept = { status: 200, dropped: { seq: 1, piece_id: 3, bench_id: 9, turn_id: 70 } };
const dog = new File(['y'], 'dog.jpg', { type: 'image/jpeg' });

beforeEach(() => {
  g.sent = [];
  g.uploads = [];
  g.answers = [];
  g.refreshes = 0;
  dropped.value = { working: false, bench: null, said: null };
});

test('each file is its own call to the chat, then the chat is read back and the words go in it', async () => {
  g.answers = [kept, kept];
  await dropInChat([cat, dog]);
  assert.deepEqual(g.uploads, [[5, 'cat.jpg'], [5, 'dog.jpg']]);
  assert.equal(g.refreshes, 1);
  assert.deepEqual(g.sent, ['I put this here.']);
  assert.equal(dropped.value.working, false);
  assert.equal(dropped.value.said, null);
});

test('a chat with no bench yet takes the drop just the same', async () => {
  g.chat.bench_id = null;
  g.answers = [kept];
  await dropInChat([cat]);
  assert.deepEqual(g.uploads, [[5, 'cat.jpg']]);
  g.chat.bench_id = 9;
});

test('a refused file says why and sends nothing', async () => {
  g.answers = [{ status: 413 }];
  await dropInChat([cat]);
  assert.deepEqual(g.sent, []);
  assert.match(dropped.value.said ?? '', /larger than a bench takes/);
});

test('one refused file among kept ones says why and the others still go', async () => {
  g.answers = [{ status: 415 }, kept];
  await dropInChat([cat, dog]);
  assert.equal(g.uploads.length, 2);
  assert.deepEqual(g.sent, ['I put this here.']);
  assert.ok(dropped.value.said);
});
