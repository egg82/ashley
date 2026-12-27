import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

Object.assign(globalThis, {
  matchMedia: () => ({ matches: false, addEventListener() {}, removeEventListener() {} }),
  location: { search: '', pathname: '/chat/5', hash: '', origin: 'http://x' },
  document: { hidden: false, documentElement: { dataset: {} }, querySelector: () => null, addEventListener() {}, removeEventListener() {} },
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
globalThis.fetch = (async (input: string, init?: { method?: string; body?: string }) => {
  calls.push(`${init?.method ?? 'GET'} ${input}`);
  const ok = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });
  if (input === '/api/chats/5') return ok({ id: 5, title: 'Shelf', bench_id: 9, created_at: '', last_active_at: '' });
  if (input.startsWith('/api/chats/5/conversations')) return ok({ talks: talksPage, next: null });
  if (input === '/api/benches/9') return ok({ bench: { id: 9 }, pieces: [piece(7)], shelf: [piece(8)], recent: [], asks: [], undo_next: null, links: [] });
  if (input === '/api/workshop/kinds') return ok({ kinds: [] });
  if (input === '/api/chats/5/messages') {
    said.push(init?.body ?? '');
    return ok({ body: 'sure', follows: false });
  }
  if (input.startsWith('/api/chats?')) return ok({ chats: [], next: null });
  return ok({}, 404);
}) as unknown as typeof fetch;

const built = await build({
  stdin: {
    contents: "export * from './openChat.ts';",
    resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'ts',
  },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent',
  loader: { '.css': 'empty', '.woff2': 'empty', '.woff': 'empty' },
});
const chat = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as typeof import('./openChat');
const settled = () => new Promise((r) => setTimeout(r, 30));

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
