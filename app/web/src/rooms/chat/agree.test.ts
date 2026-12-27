import assert from 'node:assert/strict';
import { test } from 'node:test';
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

const calls: string[] = [];
/** What her held turn and anything after it are read back as; a test may put an agreement after it. */
let after: object[] = [];
let waits: number | null = 4;
let refuse: { status: number; code: string } | null = null;
globalThis.fetch = (async (input: string, init?: { method?: string }) => {
  calls.push(`${init?.method ?? 'GET'} ${input}`);
  if (refuse && init?.method === 'POST') return new Response(JSON.stringify({ code: refuse.code }), { status: refuse.status });
  const ok = (body: unknown) => new Response(JSON.stringify(body), { status: 200 });
  const held = { id: 2, author: 'ashley', text: 'Shall I?', at: '2026-12-01T10:00:00Z', follows: false, continued_on: null,
    attachment: null, runs: [], looks: [], working: false, agree: waits, voiced: false, piece_ids: [], brought_up: [], searched: [], answer_choices: [], unmeasured_figures: [] };
  if (input === '/api/chats/5') return ok({ id: 5, title: 'Shelf', bench_id: null, created_at: '', last_active_at: '' });
  if (input.startsWith('/api/chats/5/conversations')) {
    return ok({ talks: [{ id: 21, state: 'open', started_at: held.at, last_activity_at: held.at, turns: [held, ...after.map((more) => ({ ...held, ...more }))] }], next: null });
  }
  return ok({ conversation_id: 21, agreed: { interrupted: false, carried: [{ summary: 'Lamp', status: 'ran' }] } });
}) as unknown as typeof fetch;

// The chat's two pages are bundled with the real chat store and no renderer: the hooks hold nothing and run nothing.
const stubs: Record<string, string> = {
  'preact/hooks': `export const useState = (v) => [v, () => {}]; export const useRef = () => ({ current: null });
    export const useEffect = () => {}; export const useLayoutEffect = () => {}; export const useMemo = (f) => f();
    export const useId = () => 'i'; export const useContext = () => null; export const useCallback = (f) => f;`,
  'preact-iso': `export const useLocation = () => ({ path: '/chat/5', url: '/chat/5', route() {} });`,
};
const built = await build({
  stdin: {
    contents: "export { ChatRoom } from './ChatRoom.tsx'; export { BenchCaption } from './BenchCaption.tsx'; export { loadChat, enterChat, leaveChat } from './openChat.ts';",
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
  typeof import('./ChatRoom') & typeof import('./BenchCaption') & typeof import('./openChat');
const settled = () => new Promise((r) => setTimeout(r, 30));

type Node = VNode<Record<string, unknown>>;
const DRAWN = new Set(['Turns', 'Thread', 'Said', 'Held', 'AgreeButton', 'TapButtons', 'BenchCaption']);

/** The buttons under `node` by what they say, drawing the components on the way to them. */
function buttonsIn(node: unknown): Node[] {
  if (Array.isArray(node)) return node.flatMap(buttonsIn);
  if (!node || typeof node !== 'object') return [];
  const { type, props } = node as Node;
  if (typeof type === 'function' && DRAWN.has(type.name)) return buttonsIn((type as (p: unknown) => unknown)(props));
  if (type === 'button') return [node as Node];
  return buttonsIn(props.children);
}
const tapIn = (node: unknown, label: string) => buttonsIn(node).find((b) => [b.props.children].flat().includes(label));

/** Each tap answers a proposal of its own, since an answered one draws no buttons. */
let next = 10;
const SCREENS = [
  ['the chat', () => page.ChatRoom()],
  ["the chat's bench view", () => page.BenchCaption({ mark: null })],
] as const;
for (const [name, draw] of SCREENS) {
  for (const [label, route] of [['Agree', 'agree'], ['No thanks', 'decline']] as const) {
    test(`${label} on ${name} posts its own route and reads that chat back, not her own conversation`, async (t) => {
      waits = next++;
      page.enterChat(5);
      // Left even when an assertion fails, or the chat's read-back timer keeps the run alive.
      t.after(() => { waits = 4; page.leaveChat(); });
      await settled();
      const button = tapIn(draw(), label);
      assert.ok(button, `the held line draws ${label}`);
      calls.length = 0;
      (button.props.onClick as () => void)();
      assert.deepEqual(buttonsIn(draw()).filter((b) => b.props.disabled).length, 2, 'both are off while one works');
      await settled();
      assert.ok(calls.includes(`POST /api/chat/${route}`), calls.join());
      assert.ok(calls.includes('GET /api/chats/5'), calls.join());
      assert.ok(!calls.includes('GET /api/chat/conversation'), calls.join());
    });
  }
}

test('a tap that was refused says so where the buttons were, which stay only when it can be tried again', async (t) => {
  t.after(() => { waits = 4; refuse = null; page.leaveChat(); });
  for (const [name, draw] of SCREENS) {
    for (const [status, code, words, left] of [
      [409, 'gone', /Nothing is waiting/, 0],
      [409, 'expired', /too long ago/, 0],
      [409, 'not_yours', /wasn't asked of you/, 0],
      [503, 'unavailable', /didn't go through/, 2],
    ] as const) {
      waits = next++;
      refuse = { status, code };
      page.enterChat(5);
      await settled();
      (tapIn(draw(), 'Agree')!.props.onClick as () => void)();
      await settled();
      assert.match(drawn(draw()), words, `${code} on ${name}`);
      assert.equal(buttonsIn(draw()).filter((b) => ['Agree', 'No thanks'].some((l) => [b.props.children].flat().includes(l))).length, left, `${code} on ${name}`);
      page.leaveChat();
    }
  }
});

test("her names are on the buttons under the held card, and never on buttons with no card above them", async (t) => {
  t.after(() => { waits = 4; after = []; page.leaveChat(); });
  const named = { id: 3, yes_label: 'Aye', no_label: 'Nay' };
  const card = { ran: [], changed: [], proposal_id: null, choice_rows: [], held: [{ headline: 'Turn on the lamp', detail: null, why: null, bench_id: null }] };
  for (const [receipts, labels] of [[card, ['Aye', 'Nay']], [null, ['Agree', 'No thanks']]] as const) {
    waits = next++;
    after = [{ ...named, agree: waits, receipts }];
    page.enterChat(5);
    await settled();
    const buttons = buttonsIn(page.BenchCaption({ mark: null }));
    for (const label of labels) assert.ok(buttons.some((b) => [b.props.children].flat().includes(label)), `${label} in ${drawn(page.BenchCaption({ mark: null }))}`);
    page.leaveChat();
  }
});

/** What `node` draws, as text, its own components drawn too: an element's class or a component's name, then its children. */
function drawn(node: unknown): string {
  if (Array.isArray(node)) return node.map(drawn).join(' ');
  if (typeof node === 'string') return node;
  if (!node || typeof node !== 'object') return '';
  const { type, props } = node as Node;
  if (typeof type === 'function' && (DRAWN.has(type.name) || type.name === 'Agreed')) return drawn((type as (p: unknown) => unknown)(props));
  if (typeof type === 'function') return `<${type.name}> ${String(props.text ?? '')} ${drawn(props.children)}`;
  return `${String(props.class ?? '')} ${drawn(props.children)}`;
}

test("the chat's bench view shows what came of an Agree beside it, and her older line as from before it", async (t) => {
  waits = null;
  after = [{ id: 3, author: 'person', text: 'Agreed.', agreed: { interrupted: false, carried: [{ summary: 'Turn on the lamp', status: 'failed' }] } }];
  t.after(() => { waits = 4; after = []; page.leaveChat(); });
  page.enterChat(5);
  await settled();
  const caption = drawn(page.BenchCaption({ mark: null }));
  assert.match(caption, /gb-yours .*Agreed\. .*receipt-agreed +Didn't work: Turn on the lamp .*gb-hers past .*Ashley, before you agreed .*Shall I\?/);
});
