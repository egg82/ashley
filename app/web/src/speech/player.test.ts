import assert from 'node:assert/strict';
import { beforeEach, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';
import type * as Announce from './announce.ts';
import type * as Voice from './voice.ts';

// A spoken turn and an announcement share one element: bundled together as the client's build does, with the api client
// stubbed and the browser's audio faked.
const stubs: Record<string, string> = {
  '../api/speech': `export const chatVoiceUrl = (id) => '/chat/' + id;
    export const getSpokenLimits = async () => ({ max_ms: 30000, voice_s: 120 });
    export const clipVoiceUrl = (clip) => '/clip/' + clip;
    export const getClipLine = async (clip) => ({ line: 'line ' + clip });`,
  './entry': `export * as announce from './announce';
    export * as voice from './voice';`,
};
const built = await build({
  stdin: { contents: stubs['./entry']!, resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'ts' },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent',
  plugins: [{ name: 'stubs', setup(b) {
    b.onResolve({ filter: /api\/speech$/ }, (args) => ({ path: args.path, namespace: 'stub' }));
    b.onLoad({ filter: /.*/, namespace: 'stub' }, (args) => ({ contents: stubs[args.path], loader: 'js' }));
  } }],
});
const loaded = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as
  { announce: typeof Announce; voice: typeof Voice };
const { announce, voice } = loaded;

class FakeAudio {
  static made: FakeAudio[] = [];
  src = '';
  played: string[] = [];
  onended: (() => void) | null = null;
  onerror: (() => void) | null = null;
  onplaying: (() => void) | null = null;
  constructor() {
    FakeAudio.made.push(this);
  }
  play(): Promise<void> {
    this.played.push(this.src);
    return Promise.resolve();
  }
  pause(): void {}
}
Object.assign(globalThis, { Audio: FakeAudio, document: { visibilityState: 'visible' } });
const settle = () => new Promise((resolve) => setImmediate(resolve));
const played = () => FakeAudio.made[0]!.played;

beforeEach(() => {
  voice.stopVoice();
  announce.dismiss();
  FakeAudio.made[0] && (FakeAudio.made[0].played = []);
});

test('both sources play through one element', async () => {
  await announce.announced('a');
  assert.equal(FakeAudio.made.length, 1);
  voice.awaitVoice(new Set());
  voice.offer([{ id: 1, author: 'ashley', follows: false, voiced: true }]);
  assert.equal(FakeAudio.made.length, 1);
});

test('an announcement that arrives while a turn plays waits for it, and one that is playing makes the turn wait', async () => {
  voice.awaitVoice(new Set());
  voice.offer([{ id: 1, author: 'ashley', follows: false, voiced: true }]);
  await announce.announced('a');
  assert.deepEqual(played(), ['/chat/1'], 'the clip does not start over the turn');
  assert.equal(announce.announcement.value?.phase, 'playing');
  FakeAudio.made[0]!.onended!();
  assert.deepEqual(played(), ['/chat/1', '/clip/a'], 'it starts when the turn ends');
  voice.awaitVoice(new Set());
  voice.offer([{ id: 2, author: 'ashley', follows: false, voiced: true }]);
  assert.deepEqual(played(), ['/chat/1', '/clip/a'], 'the turn does not start over the clip');
  FakeAudio.made[0]!.onended!();
  assert.equal(announce.announcement.value?.phase, 'said');
  assert.deepEqual(played(), ['/chat/1', '/clip/a', '/chat/2']);
});

test('voiceNow names what plays, with its element, and is empty between sources', async () => {
  await announce.announced('a');
  assert.deepEqual({ ...voice.voiceNow.value, element: undefined }, { kind: 'clip', id: 'a', text: 'line a', element: undefined });
  assert.equal(voice.voiceNow.value?.element, FakeAudio.made[0] as unknown);
  FakeAudio.made[0]!.onended!();
  assert.equal(voice.voiceNow.value, null);
});

test('a clip that is playing does not make `sounding` true', async () => {
  await announce.announced('a');
  await settle();
  FakeAudio.made[0]!.onplaying?.();
  assert.equal(voice.sounding.value, false);
});
