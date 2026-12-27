import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';
import type * as Chat from './chat.ts';

// chat.ts reaches the api, the live feed, the session, her state and the voice owner, none of which runs here: each is a
// stand-in, and the voice owner and the api write what they were asked to `globalThis.calls`, in order. The point is
// what the room tells the voice owner when a message is sent, typed or said aloud.
const stubs: Record<string, string> = {
  '../../api/client': `export class ApiError extends Error {}
    export const sendChat = async (body) => { globalThis.calls.push(['send', body.said_aloud]); return { conversation_id: 1, body: 'ok', follows: false }; };
    export const getChat = async () => globalThis.conversation;
    export const rememberTurn = async () => ({});`,
  '../../api/speech': `export const chatVoiceUrl = (id) => '/chat/' + id;
    export const transcribeChat = async () => ({ text: '' });`,
  '../../session/live': `export const liveUp = { value: true }; export const onResync = () => () => {};
    export const onThreadTurn = () => () => {}; export const onTurnFailed = () => () => {};`,
  '../../session/session': `export const load = async () => {};`,
  '../../shell/her/state': `const none = () => {};
    export const herAsked = none, herHears = none, herNoReply = none, herRoomLeft = none, herWorking = none,
      roomReached = none, herRemembered = none, herRemembering = none, herVoicePlaying = none, herReplied = none, herSaidLater = none;
    export const herState = { value: 'idle' };`,
  '../../speech/talk': `export const talk = () => ({ cancel() {} });`,
  '../../speech/voice': `export const awaitVoice = (seen) => globalThis.calls.push(['await', [...seen]]);
    export const stopVoice = () => globalThis.calls.push(['stop']);
    export const offer = () => {}; export const voiceRoute = () => {}; export const owns = () => false;
    export const sounding = { value: false };`,
};
const built = await build({
  entryPoints: [fileURLToPath(new URL('./chat.ts', import.meta.url))], bundle: true, write: false, format: 'esm',
  platform: 'node', logLevel: 'silent',
  plugins: [{ name: 'stubs', setup(b) {
    b.onResolve({ filter: /.*/ }, (args) => (args.path in stubs ? { path: args.path, namespace: 'stub' } : undefined));
    b.onLoad({ filter: /.*/, namespace: 'stub' }, (args) => ({ contents: stubs[args.path], loader: 'js',
      resolveDir: fileURLToPath(new URL('../../..', import.meta.url)) }));
  } }],
});
const chat = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as typeof Chat;
const g = globalThis as { calls?: unknown[]; conversation?: unknown };
const calls = (g.calls = []);
const turn = (id: number, author: string, voiced = false) => ({
  id, author, text: 't', at: '2026-11-08T10:00:00Z', follows: false, continued_on: null, attachment: null, runs: [],
  looks: [], working: false, agree: null, voiced, brought_up: [], searched: [], answer_choices: [], unmeasured_figures: [],
});
g.conversation = {
  thread: 'person:1:web', conversation_id: 1, started_at: '2026-11-08T10:00:00Z',
  turns: [turn(1, 'person'), turn(2, 'ashley', true)],
};

test('a message said aloud opens the window with the turns already shown, a typed one stops the voice', async () => {
  await chat.loadChat();
  calls.length = 0;
  await chat.send('lights on', null, true);
  assert.deepEqual(calls.filter((c) => (c as unknown[])[0] === 'await'), [['await', [1, 2]]]);
  assert.deepEqual(calls.filter((c) => (c as unknown[])[0] === 'send'), [['send', true]]);
  calls.length = 0;
  await chat.send('lights off');
  assert.deepEqual(calls.filter((c) => (c as unknown[])[0] === 'await'), []);
  assert.deepEqual(calls[0], ['stop']);
  assert.deepEqual(calls.filter((c) => (c as unknown[])[0] === 'send'), [['send', false]]);
});
