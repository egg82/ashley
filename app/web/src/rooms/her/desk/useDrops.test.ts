import assert from 'node:assert/strict';
import { beforeEach, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

// useDrops.ts is bundled with the hooks, the router, the chat drop and the paste chip replaced by stand-ins.
const stubs: Record<string, string> = {
  'preact/hooks': `export const useState = (v) => [v, () => {}];`,
  'preact-iso': `export const useLocation = () => ({ route: (to) => globalThis.routed.push(to) });`,
  '../../chat/chats': `export const chatPath = (id) => '/chat/' + id;`,
  '../../chat/drop': `export const dropInChat = async (files) => { globalThis.dropped.push(['open chat', files.length]); }; export const dropInNewChat = async (thread, files, project) => { globalThis.dropped.push([thread, files.length, project]); return globalThis.made; };`,
  '../attached': `export const pastedOn = () => {};`,
  '../attached.ts': `export const isLongPaste = () => false;`,
  '../tray': `export const addedTo = (thread, files) => { globalThis.added.push([thread, files.length]); };`,
};
const built = await build({
  entryPoints: [fileURLToPath(new URL('./useDrops.ts', import.meta.url))], bundle: true, write: false, format: 'esm',
  platform: 'node', logLevel: 'silent',
  plugins: [{ name: 'stubs', setup(b) {
    b.onResolve({ filter: /.*/ }, (args) => (args.path in stubs ? { path: args.path, namespace: 'stub' } : undefined));
    b.onLoad({ filter: /.*/, namespace: 'stub' }, (args) => ({ contents: stubs[args.path], loader: 'js' }));
  } }],
});
const { useDrops, useHandOver } = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as typeof import('./useDrops');

const g = globalThis as unknown as { routed: string[]; dropped: unknown[]; made: number | null; added: unknown[] };
const cat = new File(['x'], 'cat.jpg', { type: 'image/jpeg' });
const sent: string[] = [];
const send = async (text: string) => { sent.push(text); return null; };
const settled = () => new Promise((r) => setTimeout(r, 10));

function dropOf(text: string) {
  const e = { defaultPrevented: false, preventDefault() { e.defaultPrevented = true; },
    dataTransfer: { types: ['text/plain'], files: [], getData: (type: string) => (type === 'text/plain' ? text : '') } };
  return e as unknown as DragEvent;
}

beforeEach(() => {
  g.routed = [];
  g.dropped = [];
  g.made = 7;
  g.added = [];
  sent.length = 0;
});

test('beside a message box files wait in the tray and nothing is sent', async () => {
  await useDrops('person:1:web', send).files([cat]);
  assert.deepEqual([g.added, g.dropped, g.routed], [[['person:1:web', 1]], [], []]);
});

test('with no message box files open the chat they started', async () => {
  await useDrops('project:9', null, undefined, 9).files([cat]);
  assert.deepEqual(g.dropped, [['project:9', 1, 9]]);
  assert.deepEqual(g.routed, ['/chat/7']);
});

test('a page with no message box that takes files keeps them', async () => {
  const taken: unknown[] = [];
  await useDrops('project:9', null, async (files) => { taken.push(files.length); }).files([cat]);
  assert.deepEqual([taken, g.dropped, g.added], [[1], [], []]);
});

test('handing over outside a chat opens the chat it started', async () => {
  await useHandOver('person:1:web')([cat]);
  assert.deepEqual(g.dropped, [['person:1:web', 1, undefined]]);
  assert.deepEqual(g.routed, ['/chat/7']);
});

test('a hand-over that started no chat stays where it is', async () => {
  g.made = null;
  await useHandOver('person:1:web')([cat]);
  assert.deepEqual(g.routed, []);
});

test('handing over in a chat goes into that chat', async () => {
  await useHandOver('chat:5')([cat]);
  assert.deepEqual([g.dropped, g.routed], [[['open chat', 1]], []]);
});

test('a drop on a root inside another root is taken once', async () => {
  const inner = useDrops('person:1:web', send);
  const outer = useDrops('person:1:web', send);
  const e = dropOf('hello');
  inner.handlers.onDrop(e);
  outer.handlers.onDrop(e);
  await settled();
  assert.deepEqual(sent, ['hello']);
});

test('a page with no composer leaves dragged text alone', async () => {
  const e = dropOf('hello');
  useDrops('project:9', null).handlers.onDrop(e);
  await settled();
  assert.deepEqual([e.defaultPrevented, sent, g.dropped], [false, [], []]);
});
