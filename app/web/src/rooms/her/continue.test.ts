import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

Object.assign(globalThis, {
  matchMedia: () => ({ matches: false, addEventListener() {}, removeEventListener() {} }),
  location: { search: '', pathname: '/', hash: '', origin: 'http://x' },
  document: { hidden: false, documentElement: { dataset: {} }, querySelector: () => null, addEventListener() {}, removeEventListener() {} },
  addEventListener() {},
});

const calls: string[] = [];
let status = 200;
let release = () => {};
let held: Promise<void> | null = null;
globalThis.fetch = (async (input: string, init?: { method?: string }) => {
  calls.push(`${init?.method ?? 'GET'} ${input}`);
  if (init?.method !== 'POST') return new Response(JSON.stringify({ chats: [], next: null }));
  if (held) await held;
  return new Response(JSON.stringify({ id: 7 }), { status });
}) as typeof fetch;

const out = await build({
  entryPoints: [fileURLToPath(new URL('./continue.ts', import.meta.url))],
  bundle: true, format: 'esm', write: false, target: 'es2022',
});
const made = await import(`data:text/javascript,${encodeURIComponent(out.outputFiles[0]!.text)}`) as typeof import('./continue');

const person = { author: 'person' as const };
const hers = { author: 'ashley' as const };
const house = { author: 'household' as const };
const free = { chat_id: null, continuable: true };

test('offered when the person spoke and her answer is the last line', () => {
  assert.equal(made.under(free, [person, hers], false), 'offer');
  assert.equal(made.under(free, [person, hers, house], false), 'offer');
});

test('not offered while it waits on her, or when nobody asked her anything', () => {
  assert.equal(made.under(free, [person, hers, person], false), null);
  assert.equal(made.under(free, [person, { ...hers, follows: true }], false), null);
  assert.equal(made.under(free, [{ ...person, working: true }, hers], false), null);
  assert.equal(made.under(free, [person, hers], true), null);
  assert.equal(made.under(free, [hers], false), null);
  assert.equal(made.under(free, [], false), null);
  assert.equal(made.under({ chat_id: null, continuable: false }, [person, hers], false), null);
});

test('one that is already a chat links to it, whatever its last line', () => {
  assert.deepEqual(made.under({ chat_id: 5, continuable: false }, [person], true), { chat: '/chat/5' });
});

test('a press continues it, opens the chat and reads Recent chats; a second press while it runs does nothing', async () => {
  const opened: string[] = [];
  calls.length = 0;
  held = new Promise((done) => { release = done; });
  const first = made.carryOn(3, (p) => opened.push(p));
  const second = made.carryOn(3, (p) => opened.push(p));
  assert.ok(made.continuing.value.has(3));
  release();
  await Promise.all([first, second]);
  held = null;
  assert.deepEqual(calls.filter((c) => c.startsWith('POST')), ['POST /api/chat/conversations/3/chat']);
  assert.ok(calls.some((c) => c.startsWith('GET /api/chats?')), calls.join());
  assert.deepEqual(opened, ['/chat/7']);
  assert.equal(made.continuing.value.size, 0);
});

test('a failure is said for that conversation, opens nothing, and it can be pressed again', async () => {
  const opened: string[] = [];
  status = 503;
  await made.carryOn(4, (p) => opened.push(p));
  assert.deepEqual([...made.failed.value], [4]);
  assert.equal(opened.length, 0);
  assert.equal(made.continuing.value.size, 0);
  status = 200;
  await made.carryOn(4, (p) => opened.push(p));
  assert.deepEqual([...made.failed.value], []);
  assert.deepEqual(opened, ['/chat/7']);
});

test('her room is left unread, so coming back reads nothing earlier against the conversation it held before', async () => {
  const room = await build({
    entryPoints: [fileURLToPath(new URL('./chat.ts', import.meta.url))],
    bundle: true, format: 'esm', write: false, target: 'es2022',
  });
  const chat = await import(`data:text/javascript,${encodeURIComponent(room.outputFiles[0]!.text)}`) as typeof import('./chat');
  chat.loadState.value = 'ready';
  chat.leaveRoom();
  assert.equal(chat.loadState.value, 'loading');
});
