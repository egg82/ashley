import assert from 'node:assert/strict';
import { beforeEach, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';
import type { VNode } from 'preact';

Object.assign(globalThis, {
  matchMedia: () => ({ matches: false, addEventListener() {}, removeEventListener() {} }),
  location: { search: '', pathname: '/chat/5', hash: '', origin: 'http://x' },
  document: { hidden: false, documentElement: { dataset: {} }, querySelector: () => null, addEventListener() {}, removeEventListener() {} },
  addEventListener() {},
  history: { pushState() {}, replaceState() {} },
});
globalThis.fetch = (async () => new Response('{}', { status: 404 })) as unknown as typeof fetch;

// The pages that hold an attach button are bundled with the real drop store and no renderer: the hooks hold nothing, and
// an effect is kept so the page can be left.
const stubs: Record<string, string> = {
  'preact/hooks': `export const useState = (v) => [v, () => {}]; export const useRef = () => ({ current: null });
    export const useEffect = (f) => { globalThis.effects.push(f); }; export const useLayoutEffect = () => {}; export const useMemo = (f) => f();
    export const useId = () => 'i'; export const useContext = () => null; export const useCallback = (f) => f;`,
  'preact-iso': `export const useLocation = () => ({ path: '/chat/5', url: '/chat/5', route() {} });`,
};
const built = await build({
  stdin: {
    contents: `export { ChatRoom } from '../../chat/ChatRoom.tsx'; export { Capture } from '../home/Capture.tsx'; export { Pocket } from './Pocket.tsx';
      export { Attach } from './Attach.tsx'; export { dropped } from '../../chat/drop.ts'; export { renderToString } from 'preact-render-to-string';`,
    resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'ts',
  },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent', jsx: 'automatic', jsxImportSource: 'preact',
  loader: { '.css': 'empty', '.woff2': 'empty', '.woff': 'empty' },
  plugins: [{ name: 'stubs', setup(b) {
    b.onResolve({ filter: /.*/ }, (args) => (args.path in stubs ? { path: args.path, namespace: 'stub' } : undefined));
    b.onLoad({ filter: /.*/, namespace: 'stub' }, (args) => ({ contents: stubs[args.path], loader: 'js' }));
  } }],
});
const page = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as
  typeof import('../../chat/ChatRoom') & typeof import('../home/Capture') & typeof import('./Pocket') & typeof import('./Attach') &
  typeof import('../../chat/drop') & typeof import('preact-render-to-string');

const g = globalThis as unknown as { effects: (() => void | (() => void))[] };
type Node = VNode<Record<string, unknown>>;

/** The attach button's element under `node`. */
function attachIn(node: unknown): Node | null {
  if (Array.isArray(node)) return node.map(attachIn).find((n) => n) ?? null;
  if (!node || typeof node !== 'object') return null;
  const { type, props } = node as Node;
  return type === page.Attach ? node as Node : attachIn(props.children);
}

const talking = {} as never;
const composer = (thread: string) => ({ thread, disabled: false, send: async () => null, talking });
const pages = {
  'Home': ['person:1:web', () => page.Capture({ thread: 'person:1:web', disabled: false, onFiles() {} })],
  'the Pocket': ['person:1:web', () => page.Pocket({ open: null, head: null, thread: null, composer: composer('person:1:web') })],
  'a chat': ['chat:5', () => page.ChatRoom()],
} as const;
const note = (from: string, working = false) => ({ from, working, left: null, said: 'cat.jpg: Not added.' });

beforeEach(() => {
  g.effects = [];
});

for (const [name, [thread, draw]] of Object.entries(pages)) {
  test(`${name} shows how its own drop went, and no other page's`, () => {
    const shown = () => {
      const at = attachIn(draw());
      assert.ok(at, 'the page has an attach button');
      return page.renderToString(at);
    };
    page.dropped.value = note('chat:8');
    assert.doesNotMatch(shown(), /cat\.jpg/);
    page.dropped.value = note(thread);
    assert.match(shown(), /cat\.jpg: Not added\./);
  });
}

/** Shows chat 5's page and then leaves it. */
function visit() {
  page.ChatRoom();
  const leaving = g.effects.map((f) => f());
  leaving.forEach((leave) => leave?.());
}

test("a chat's note is gone once the chat is left", () => {
  page.dropped.value = note('chat:5');
  visit();
  assert.equal(page.dropped.value.said, null);
});

test("leaving a chat keeps another page's note, and a drop of its own still uploading", () => {
  page.dropped.value = note('person:1:web');
  visit();
  assert.equal(page.dropped.value.said, 'cat.jpg: Not added.');
  page.dropped.value = note('chat:5', true);
  visit();
  assert.equal(page.dropped.value.working, true);
});

test('the page a drop was turned away on says one is still being added, and only that page', () => {
  const busy = { from: 'chat:8', working: true, left: null, said: null };
  const shown = (from: string) => page.renderToString(page.Attach({ disabled: false, from, onFiles() {} }));
  page.dropped.value = { ...busy, turned: 'chat:5' };
  assert.match(shown('chat:5'), /still being added/);
  assert.doesNotMatch(shown('person:1:web'), /still being added/);
  page.dropped.value = busy;
  assert.doesNotMatch(shown('chat:8'), /still being added/);
});
