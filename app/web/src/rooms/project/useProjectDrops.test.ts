import assert from 'node:assert/strict';
import { beforeEach, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

// useProjectDrops.tsx and the button it gives are bundled with the drop hooks' state held here, and the router and the chat
// drop replaced by stand-ins that record what they are asked.
const stubs: Record<string, string> = {
  'preact/hooks': `export const useState = (v) => {
      const i = globalThis.at++;
      if (i >= globalThis.held.length) globalThis.held.push(v);
      return [globalThis.held[i], (next) => { globalThis.held[i] = typeof next === 'function' ? next(globalThis.held[i]) : next; }];
    };
    export const useRef = () => ({ current: null });`,
  'preact-iso': `export const useLocation = () => ({ route: (to) => globalThis.routed.push(to) });`,
  '../../chat/chats': `export const chatPath = (id) => '/chat/' + id;`,
  '../../chat/drop': `export const dropped = { get value() { return globalThis.note; } };
    export const dropInChat = async () => {};
    export const dropInNewChat = async (thread, files, project) => { globalThis.dropped.push([thread, files.length, project]); return 7; };`,
  '../attached': `export const pastedOn = () => {};`,
  '../attached.ts': `export const isLongPaste = () => false;`,
  '../tray': `export const addedTo = () => {}; export const trayOn = () => [];`,
};
const built = await build({
  stdin: {
    contents: `export { useProjectDrops } from './useProjectDrops.tsx'; export { renderToString } from 'preact-render-to-string';`,
    resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'ts',
  },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent', jsx: 'automatic', jsxImportSource: 'preact',
  plugins: [{ name: 'stubs', setup(b) {
    b.onResolve({ filter: /.*/ }, (args) => (args.path in stubs ? { path: args.path, namespace: 'stub' } : undefined));
    b.onLoad({ filter: /.*/, namespace: 'stub' }, (args) => ({ contents: stubs[args.path], loader: 'js' }));
  } }],
});
const { useProjectDrops, renderToString } = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as
  typeof import('./useProjectDrops') & typeof import('preact-render-to-string');

const g = globalThis as unknown as { at: number; held: unknown[]; routed: string[]; dropped: unknown[];
  note: { from: string; working: boolean; left: number | null; said: string | null } };
const cat = new File(['x'], 'cat.jpg', { type: 'image/jpeg' });
const draw = (closed: boolean) => { g.at = 0; return useProjectDrops(9, closed); };
const settled = () => new Promise((r) => setTimeout(r, 10));

function dropOfFiles() {
  const e = { defaultPrevented: false, preventDefault() { e.defaultPrevented = true; },
    dataTransfer: { types: ['Files'], files: [cat], getData: () => '' } };
  return e as unknown as DragEvent;
}

beforeEach(() => {
  g.held = [];
  g.routed = [];
  g.dropped = [];
  g.note = { from: '', working: false, left: null, said: null };
});

test('a drop on an open project starts a chat in it and opens it', async () => {
  draw(false).handlers.onDrop(dropOfFiles());
  await settled();
  assert.deepEqual(g.dropped, [['project:9', 1, 9]]);
  assert.deepEqual(g.routed, ['/chat/7']);
  assert.equal(draw(false).why, null);
});

test('an open project has the button and shows a drag', () => {
  assert.match(renderToString(draw(false).add!), />Add a file</);
  draw(false).handlers.onDragEnter(dropOfFiles());
  assert.equal(draw(false).over, true);
});

test('a closed project has no button, shows no target, and a drop says why and sends nothing', async () => {
  assert.equal(draw(true).add, null);
  draw(true).handlers.onDragEnter(dropOfFiles());
  assert.equal(draw(true).over, false);
  assert.equal(draw(true).why, null);
  draw(true).handlers.onDrop(dropOfFiles());
  await settled();
  assert.match(draw(true).why ?? '', /closed/);
  assert.deepEqual([g.dropped, g.routed], [[], []]);
});

test('the button says only how this project\'s own drop went', () => {
  g.note = { from: 'project:9', working: false, left: 4, said: 'cat.jpg: Not added.' };
  const own = renderToString(draw(false).add!);
  assert.match(own, /cat\.jpg: Not added\./);
  assert.match(own, /href="\/chat\/4"/);
  g.note = { from: 'person:1:web', working: true, left: 4, said: 'cat.jpg: Not added.' };
  const other = renderToString(draw(false).add!);
  assert.doesNotMatch(other, /cat\.jpg|Adding it/);
  assert.match(other, /disabled/);
});
