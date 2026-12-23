import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

const listeners: Record<string, (() => void)[]> = {};
Object.assign(globalThis, {
  matchMedia: () => ({ matches: false, addEventListener() {}, removeEventListener() {} }),
  location: { search: '', pathname: '/chat/5', hash: '', origin: 'http://x' },
  document: { hidden: false, documentElement: { dataset: {} }, querySelector: () => null,
    addEventListener(n: string, f: () => void) { (listeners[n] ??= []).push(f); }, removeEventListener() {} },
  addEventListener() {},
  history: { pushState() {}, replaceState() {} },
});

const turn = (id: number, author: string, text: string, piece_ids: number[] = []) => ({
  id, author, text, at: '2026-12-01T10:00:00Z', follows: false, continued_on: null, attachment: null, runs: [], looks: [],
  working: false, agree: null, voiced: false, piece_ids, brought_up: [], searched: [], answer_choices: [], unmeasured_figures: [],
});
const piece = (id: number) => ({ id, kind: 'document', title: `Piece ${id}`, body: 'x', changed_author: 'ashley', changed_at: '2026-12-01T10:00:00Z' });
const talksPage = [
  { id: 22, state: 'open', started_at: '2026-12-02T10:00:00Z', last_activity_at: '2026-12-02T10:05:00Z', turns: [turn(3, 'person', 'again'), turn(4, 'ashley', 'done', [8])] },
  { id: 21, state: 'closed', started_at: '2026-12-01T10:00:00Z', last_activity_at: '2026-12-01T10:05:00Z', turns: [turn(1, 'person', 'first'), turn(2, 'ashley', 'made it', [7])] },
];
const calls: string[] = [];
const said: string[] = [];
/** The cursor the newest page hands out, and the conversation read with it. */
let further: string | null = null;
const earlier = { id: 20, state: 'closed', started_at: '2026-11-30T10:00:00Z', last_activity_at: '2026-11-30T10:05:00Z', turns: [turn(0, 'person', 'long ago')] };
let benchId: number | null = 9;
/** Her answer to a message is held until this settles. */
let answered: Promise<unknown> = Promise.resolve();
globalThis.fetch = (async (input: string, init?: { method?: string; body?: string }) => {
  calls.push(`${init?.method ?? 'GET'} ${input}`);
  const ok = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });
  if (input === '/api/chats/5') return ok({ id: 5, title: 'Shelf', bench_id: benchId, created_at: '', last_active_at: '' });
  if (input.startsWith('/api/chats/5/conversations')) return ok(input.includes('before=') ? { talks: [earlier], next: null } : { talks: talksPage, next: further });
  if (input === '/api/benches/9') return ok({ bench: { id: 9 }, pieces: [piece(7)], shelf: [piece(8)], recent: [], asks: [], undo_next: null, links: [] });
  if (input === '/api/workshop/kinds') return ok({ kinds: [] });
  if (input === '/api/chats/5/messages') {
    said.push(init?.body ?? '');
    await answered;
    return ok({ body: 'sure', follows: false });
  }
  if (input.startsWith('/api/chats?')) return ok({ chats: [], next: null });
  return ok({}, 404);
}) as unknown as typeof fetch;

const built = await build({
  stdin: {
    contents: "export * from './openChat.ts'; export { herState } from '../../shell/her/state.ts'; export { status } from '../../session/session.ts';",
    resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'ts',
  },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent',
  loader: { '.css': 'empty', '.woff2': 'empty', '.woff': 'empty' },
});
const chat = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as typeof import('./openChat') & Pick<typeof import('../../shell/her/state'), 'herState'> & Pick<typeof import('../../session/session'), 'status'>;
const settled = () => new Promise((r) => setTimeout(r, 30));

test('a chat reads its conversations oldest first, each turn with the pieces it made, from the chat bench', async () => {
  chat.enterChat(5);
  await settled();
  assert.equal(chat.loadState.value, 'ready');
  assert.equal(chat.summary.value?.title, 'Shelf');
  assert.deepEqual(chat.talks.value.map((t) => t.conversation), [21, 22]);
  assert.deepEqual(chat.talks.value.map((t) => t.lines.map((l) => l.text)), [['first', 'made it'], ['again', 'done']]);
  assert.deepEqual([...chat.talks.value[0]!.pieces], [[2, [7]]]);
  assert.deepEqual([...chat.talks.value[1]!.pieces], [[4, [8]]]);
  assert.deepEqual([...chat.piecesById.value.keys()].sort(), [7, 8]);
  assert.ok(calls.includes('GET /api/benches/9'));
  chat.leaveChat();
});

test('conversations read further back go above those shown', async () => {
  further = 'c1';
  chat.enterChat(5);
  await settled();
  await chat.readFurtherBack();
  assert.deepEqual(chat.talks.value.map((t) => t.conversation), [20, 21, 22]);
  assert.equal(chat.hasMore.value, false);
  chat.leaveChat();
  further = null;
});

test('a chat with no bench has no pieces, and no bench is read', async () => {
  benchId = null;
  calls.length = 0;
  chat.enterChat(5);
  await settled();
  assert.equal(chat.bench.value, null);
  assert.equal(chat.piecesById.value.size, 0);
  assert.equal(calls.some((c) => c.includes('/api/benches/')), false);
  chat.leaveChat();
  benchId = 9;
});

test('a message goes to the chat, shows at the end of the newest conversation, and the chat is read back', async () => {
  chat.enterChat(5);
  await settled();
  calls.length = 0;
  const sent = chat.send('and a brace', null);
  assert.equal(chat.sending.value, true);
  assert.equal(chat.talks.value.at(-1)!.lines.at(-1)!.text, 'and a brace');
  await sent;
  assert.ok(calls.includes('POST /api/chats/5/messages'));
  assert.ok(calls.includes('GET /api/chats/5'));
  assert.equal(chat.sending.value, false);
  chat.leaveChat();
});

test('a chat the server does not know says it is missing', async () => {
  chat.enterChat(6);
  await settled();
  assert.equal(chat.loadState.value, 'missing');
  chat.leaveChat();
});

test('words left for a chat are sent once, when its page is entered', async () => {
  const posts = () => calls.filter((c) => c === 'POST /api/chats/5/messages').length;
  calls.length = 0;
  chat.sayOnEntering(5, 'what is this', 'a long paste');
  try {
    chat.enterChat(6);
    await settled();
    assert.equal(posts(), 0);
    chat.enterChat(5);
    await settled();
    chat.enterChat(5);
    await settled();
    assert.equal(posts(), 1);
    assert.deepEqual(JSON.parse(said.at(-1)!).attachment, { title: null, text: 'a long paste' });
  } finally {
    chat.leaveChat();
  }
});

test('a later line of hers read back is a moment of speaking, but not on the first read or while a message is going', async (t) => {
  const open = talksPage[0]!;
  const had = open.turns;
  t.after(() => {
    chat.leaveChat();
    open.turns = had;
  });
  // Until the session is known she reads as thinking, which outranks a moment of speaking.
  chat.status.value = 'signed-in';
  chat.enterChat(5);
  await settled();
  assert.notEqual(chat.herState.value, 'speaking');
  let answer = () => {};
  answered = new Promise<void>((r) => (answer = r));
  const going = chat.send('and another');
  open.turns = [...open.turns, turn(5, 'ashley', 'looking')];
  await chat.refresh();
  assert.notEqual(chat.herState.value, 'speaking');
  chat.leaveChat();
  answer();
  await going;
  chat.enterChat(5);
  await settled();
  assert.notEqual(chat.herState.value, 'speaking');
  open.turns = [...open.turns, turn(6, 'ashley', 'found it')];
  await chat.refresh();
  assert.equal(chat.herState.value, 'speaking');
});
