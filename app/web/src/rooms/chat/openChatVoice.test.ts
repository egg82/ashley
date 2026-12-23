import assert from 'node:assert/strict';
import { afterEach, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

/** The page's `<audio>` element: it records what it was told to play and can refuse, as a phone browser does. */
const played: string[] = [];
let paused = 0;
let refuses = false;
let audio: FakeAudio | null = null;
class FakeAudio {
  src = '';
  onended: (() => void) | null = null;
  onerror: (() => void) | null = null;
  onplaying: (() => void) | null = null;
  constructor() {
    audio = this;
  }
  play(): Promise<void> {
    played.push(this.src);
    return refuses ? Promise.reject(new DOMException('no', 'NotAllowedError')) : Promise.resolve();
  }
  pause(): void {
    paused++;
  }
}
Object.assign(globalThis, {
  Audio: FakeAudio,
  matchMedia: () => ({ matches: false, addEventListener() {}, removeEventListener() {} }),
  location: { search: '', pathname: '/chat/5', hash: '', origin: 'http://x' },
  document: { hidden: false, documentElement: { dataset: {} }, querySelector: () => null, addEventListener() {}, removeEventListener() {} },
  addEventListener() {},
  history: { pushState() {}, replaceState() {} },
});

const turn = (id: number, author: string, voiced = false) => ({
  id, author, text: 't', at: '2026-12-01T10:00:00Z', follows: false, continued_on: null, attachment: null, runs: [], looks: [],
  working: false, agree: null, voiced, piece_ids: [], brought_up: [], searched: [], answer_choices: [], unmeasured_figures: [],
});
let turns = [turn(1, 'person'), turn(2, 'ashley', true)];
/** A message posted to the chat stores her voiced answer, so the next read lists it. */
globalThis.fetch = (async (input: string) => {
  const ok = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });
  if (input === '/api/chats/5') return ok({ id: 5, title: 'Shelf', bench_id: null, created_at: '', last_active_at: '' });
  if (input.startsWith('/api/chats/5/conversations'))
    return ok({ talks: [{ id: 21, state: 'open', started_at: '2026-12-01T10:00:00Z', last_activity_at: '2026-12-01T10:00:00Z', turns }], next: null });
  if (input === '/api/chats/5/messages') {
    turns = [...turns, turn(turns.length + 1, 'person'), turn(turns.length + 2, 'ashley', true)];
    return ok({ body: 'sure', follows: false });
  }
  if (input === '/api/spoken/limits') return ok({ voice_s: 60 });
  if (input.startsWith('/api/chats?')) return ok({ chats: [], next: null });
  return ok({}, 404);
}) as unknown as typeof fetch;

const built = await build({
  stdin: {
    contents: "export * from './openChat.ts'; export { state as voice } from '../../speech/voice.ts'; export { herState, herVoiced } from '../../shell/her/state.ts'; export { status } from '../../session/session.ts';",
    resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'ts',
  },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent',
  loader: { '.css': 'empty', '.woff2': 'empty', '.woff': 'empty' },
});
const chat = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as
  typeof import('./openChat') & { voice: typeof import('../../speech/voice').state } &
  Pick<typeof import('../../shell/her/state'), 'herState' | 'herVoiced'> & Pick<typeof import('../../session/session'), 'status'>;
const settled = () => new Promise((r) => setTimeout(r, 30));

/** A voice left playing holds a timer of `voice_s`, so every test leaves the page, a failed one too. */
afterEach(() => chat.leaveChat());

async function entered(): Promise<void> {
  refuses = false;
  chat.enterChat(5);
  await settled();
  played.length = 0;
}

test('her answer to a message said aloud plays from the chat route, and one already shown does not', async () => {
  await entered();
  assert.deepEqual(played, []);
  await chat.send('lights on', null, true);
  assert.deepEqual(played, [`/api/chats/5/turns/${turns.at(-1)!.id}/voice`]);
  assert.equal(chat.voice.value?.phase, 'playing');
});

test('a typed message stays silent, and stops what was playing', async () => {
  await entered();
  await chat.send('lights on', null, true);
  played.length = 0;
  await chat.send('lights off');
  assert.deepEqual(played, []);
  assert.equal(chat.voice.value, null);
});

test('leaving the chat stops the voice', async () => {
  await entered();
  await chat.send('lights on', null, true);
  const before = paused;
  chat.leaveChat();
  assert.equal(chat.voice.value, null);
  assert.equal(paused, before + 1);
});

test('a browser that refuses to start it leaves the turn blocked, for the play control', async () => {
  await entered();
  refuses = true;
  await chat.send('lights on', null, true);
  await settled();
  assert.deepEqual(chat.voice.value, { turn: turns.at(-1)!.id, phase: 'blocked' });
});

test('her state speaks while her voice sounds, not for the reply landing', async () => {
  await entered();
  chat.status.value = 'signed-in';
  await chat.send('lights on', null, true);
  assert.equal(chat.herState.value, 'idle');
  audio!.onplaying!();
  assert.equal(chat.herVoiced.value, true);
  chat.leaveChat();
  assert.equal(chat.herVoiced.value, false);
});
