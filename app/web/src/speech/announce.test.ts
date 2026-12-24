import assert from 'node:assert/strict';
import { beforeEach, mock, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';
import type * as Announce from './announce.ts';

// announce.ts imports extensionless siblings, so it is bundled as the client's own build does and loaded from that
// bundle, with the api client replaced by a stand-in whose lines `lines` scripts, and the browser's audio and page
// visibility by the fakes below.
const stubs: Record<string, string> = {
  '../api/speech': `export const clipVoiceUrl = (clip) => '/clip/' + clip;
    export const getClipLine = async (clip) => {
      const line = globalThis.lines[clip];
      if (line === undefined) throw new Error('404');
      return { line };
    };`,
};
const built = await build({
  entryPoints: [fileURLToPath(new URL('./announce.ts', import.meta.url))], bundle: true, write: false, format: 'esm',
  platform: 'node', logLevel: 'silent',
  plugins: [{ name: 'stubs', setup(b) {
    b.onResolve({ filter: /.*/ }, (args) => (args.path in stubs ? { path: args.path, namespace: 'stub' } : undefined));
    b.onLoad({ filter: /.*/, namespace: 'stub' }, (args) => ({ contents: stubs[args.path], loader: 'js' }));
  } }],
});
const code = built.outputFiles[0]!.text;
const announce = (await import(`data:text/javascript;base64,${Buffer.from(code).toString('base64')}`)) as typeof Announce;

class FakeAudio {
  static made: FakeAudio[] = [];
  static refuse: 'none' | 'blocked' | 'other' = 'none';
  src = '';
  played: string[] = [];
  paused = 0;
  onended: (() => void) | null = null;
  onerror: (() => void) | null = null;
  constructor() {
    FakeAudio.made.push(this);
  }
  play(): Promise<void> {
    this.played.push(this.src);
    if (FakeAudio.refuse === 'blocked') return Promise.reject(new DOMException('no', 'NotAllowedError'));
    return FakeAudio.refuse === 'other' ? Promise.reject(new DOMException('no', 'AbortError')) : Promise.resolve();
  }
  pause(): void {
    this.paused++;
  }
}
const page = { visibilityState: 'visible' as 'visible' | 'hidden' };
const world = globalThis as unknown as { lines: Record<string, string> };
Object.assign(globalThis, { Audio: FakeAudio, document: page });

const settle = () => new Promise((resolve) => setImmediate(resolve));
const played = () => FakeAudio.made.flatMap((a) => a.played);

beforeEach(async () => {
  world.lines = {};
  announce.dismiss();
  await settle();
  FakeAudio.made.forEach((a) => (a.played = []));
  FakeAudio.refuse = 'none';
  page.visibilityState = 'visible';
  world.lines = { a: 'Someone is at the front door.', b: 'The door is open.' };
});

test('a page in the foreground shows the line and plays the clip, and the line leaves a while after it ends', async () => {
  mock.timers.enable({ apis: ['setTimeout'] });
  try {
    await announce.announced('a');
    assert.deepEqual(announce.announcement.value, { clip: 'a', line: 'Someone is at the front door.', phase: 'playing' });
    assert.deepEqual(played(), ['/clip/a']);
    FakeAudio.made[0]!.onended!();
    assert.equal(announce.announcement.value?.phase, 'said');
    mock.timers.tick(announce.LINGER_MS - 1);
    assert.equal(announce.announcement.value?.clip, 'a', 'the line stays until the linger is over');
    mock.timers.tick(1);
    assert.equal(announce.announcement.value, null);
  } finally {
    mock.timers.reset();
  }
});

test('a page in the background takes nothing, and a clip whose line cannot be read plays nothing', async () => {
  page.visibilityState = 'hidden';
  await announce.announced('a');
  page.visibilityState = 'visible';
  await announce.announced('gone');
  assert.equal(announce.announcement.value, null);
  assert.deepEqual(played(), []);
});

test('a refused play shows a play control, and the tap plays it', async () => {
  FakeAudio.refuse = 'blocked';
  await announce.announced('a');
  await settle();
  assert.equal(announce.announcement.value?.phase, 'blocked');
  FakeAudio.refuse = 'none';
  announce.playAnnouncement();
  assert.equal(announce.announcement.value?.phase, 'playing');
  assert.deepEqual(played(), ['/clip/a', '/clip/a']);
});

test('a play that fails another way leaves the line as said, not a play control', async () => {
  FakeAudio.refuse = 'other';
  await announce.announced('a');
  await settle();
  assert.equal(announce.announcement.value?.phase, 'said');
});

const shown = () => announce.announcement.value && [announce.announcement.value.clip, announce.announcement.value.phase];
const end = async () => {
  FakeAudio.made[0]!.onended!();
  await settle();
};

test('one that arrives while another plays waits, and they start in order of arrival as each ends', async () => {
  world.lines.c = 'Dinner.';
  await announce.announced('a');
  await announce.announced('b');
  await announce.announced('c');
  assert.deepEqual(shown(), ['a', 'playing']);
  assert.deepEqual(played(), ['/clip/a']);
  await end();
  assert.deepEqual(shown(), ['b', 'playing']);
  await end();
  assert.deepEqual(shown(), ['c', 'playing']);
  assert.deepEqual(played(), ['/clip/a', '/clip/b', '/clip/c']);
});

test('one that only lingers is replaced at once, and its linger does not take the newer one away', async () => {
  mock.timers.enable({ apis: ['setTimeout'] });
  try {
    await announce.announced('a');
    FakeAudio.made[0]!.onended!();
    await announce.announced('b');
    assert.deepEqual(shown(), ['b', 'playing']);
    mock.timers.tick(announce.LINGER_MS);
    assert.deepEqual(shown(), ['b', 'playing']);
  } finally {
    mock.timers.reset();
  }
});

test('dismissing takes away the one showing and stops the voice, and the next then starts', async () => {
  await announce.announced('a');
  await announce.announced('b');
  const paused = FakeAudio.made[0]!.paused;
  announce.dismiss();
  assert.equal(FakeAudio.made[0]!.paused, paused + 1);
  await settle();
  assert.deepEqual(shown(), ['b', 'playing']);
  announce.dismiss();
  await settle();
  assert.equal(shown(), null);
  assert.deepEqual(played(), ['/clip/a', '/clip/b']);
});

test('a refused play gives way to one that waits, and to one that comes later', async () => {
  world.lines.c = 'Dinner.';
  FakeAudio.refuse = 'blocked';
  void announce.announced('a');
  await announce.announced('b');
  await settle();
  assert.deepEqual(shown(), ['b', 'blocked']);
  await announce.announced('c');
  await settle();
  assert.deepEqual(shown(), ['c', 'blocked']);
});

test('a tap on the blocked one while the next line is read plays it, and the next still waits its turn', async () => {
  FakeAudio.refuse = 'blocked';
  await announce.announced('a');
  await settle();
  FakeAudio.refuse = 'none';
  const coming = announce.announced('b');
  announce.playAnnouncement();
  await coming;
  assert.deepEqual(shown(), ['a', 'playing']);
  await end();
  assert.deepEqual(shown(), ['b', 'playing']);
});

test('a play that fails another way, and a waiting line that can no longer be read, do not hold the next', async () => {
  world.lines.c = 'Dinner.';
  await announce.announced('a');
  await announce.announced('b');
  await announce.announced('c');
  delete world.lines.b;
  await end();
  assert.deepEqual(shown(), ['c', 'playing']);
  world.lines.a = 'Again.';
  FakeAudio.refuse = 'other';
  announce.dismiss();
  await announce.announced('a');
  await announce.announced('b');
  await settle();
  assert.equal(announce.announcement.value?.phase, 'said');
});

test('a waiting one still takes its turn when the page has left the foreground', async () => {
  await announce.announced('a');
  await announce.announced('b');
  page.visibilityState = 'hidden';
  await end();
  assert.deepEqual(shown(), ['b', 'playing']);
});

test('the same clip told twice plays once, showing or waiting', async () => {
  await Promise.all([announce.announced('a'), announce.announced('a')]);
  await announce.announced('b');
  await announce.announced('b');
  await announce.announced('a');
  await end();
  await end();
  assert.deepEqual(played(), ['/clip/a', '/clip/b']);
  assert.deepEqual(shown(), ['b', 'said']);
});

test('a camera feed the live feed raises opens at once while words wait', async () => {
  const feed: Record<string, string> = {
    '../api/client': 'export const liveFeed = () => null;',
    '../shell/her/moves': 'export const herMoved = () => {}; export const benchChangedBy = () => {};',
    '../shell/her/state': 'export const herLive = () => {}; export const herLiveLost = () => {};',
    '../api/screens': 'export const reportVisibility = async () => {};',
    '../camera/card': 'export const screenCard = { read: async () => { globalThis.cameraReads++; } };',
    './screen': 'export const screenToken = "t"; export const benchChatShown = { value: null }; export const createReporting = () => ({ start() {}, stop() {} });',
    './feed': 'export const createFeed = (_open, handlers) => { globalThis.feed = handlers; return { up: () => false }; };',
  };
  const live = await build({
    entryPoints: [fileURLToPath(new URL('../session/live.ts', import.meta.url))], bundle: true, write: false,
    format: 'esm', platform: 'node', logLevel: 'silent',
    plugins: [{ name: 'stubs', setup(b) {
      const all = { ...stubs, ...feed };
      b.onResolve({ filter: /.*/ }, (args) => (args.path in all ? { path: args.path, namespace: 'stub' } : undefined));
      b.onLoad({ filter: /.*/, namespace: 'stub' }, (args) => ({ contents: all[args.path], loader: 'js' }));
    } }],
  });
  const heard = globalThis as unknown as { feed: { heard(event: object): void }; cameraReads: number };
  heard.cameraReads = 0;
  await import(`data:text/javascript;base64,${Buffer.from(live.outputFiles[0]!.text).toString('base64')}`);
  heard.feed.heard({ type: 'announce', clip: 'a' });
  heard.feed.heard({ type: 'announce', clip: 'b' });
  await settle();
  heard.feed.heard({ type: 'feed' });
  assert.equal(heard.cameraReads, 1);
  assert.deepEqual(played(), ['/clip/a'], 'b waits');
});
