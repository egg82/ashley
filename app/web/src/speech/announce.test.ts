import assert from 'node:assert/strict';
import { beforeEach, test } from 'node:test';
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

test('a page in the background takes nothing, and a clip whose line cannot be read plays nothing', async () => {
  page.visibilityState = 'hidden';
  await announce.announced('a');
  page.visibilityState = 'visible';
  await announce.announced('gone');
  assert.equal(announce.announcement.value, null);
  assert.deepEqual(played(), []);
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

test('one that waits gets its turn however the one before ends', async () => {
  const ways: Record<string, () => void | Promise<void>> = {
    'dismissed': () => announce.dismiss(),
    'refused by the browser': () => { FakeAudio.refuse = 'blocked'; },
    'failed another way': () => { FakeAudio.refuse = 'other'; },
    'ended after the page left the foreground': () => { page.visibilityState = 'hidden'; return end(); },
    'ended, and the line after it can no longer be read': () => { delete world.lines.b; return end(); },
  };
  for (const [way, happens] of Object.entries(ways)) {
    page.visibilityState = 'visible';
    FakeAudio.refuse = 'none';
    world.lines = { a: 'Someone is at the front door.', b: 'The door is open.', c: 'Dinner.' };
    FakeAudio.made.forEach((audio) => (audio.played = []));
    const refused = way.startsWith('refused') || way.startsWith('failed');
    if (refused) await happens();
    await Promise.all([announce.announced('a'), announce.announced('b'), announce.announced('c')]);
    if (!refused) await happens();
    await settle();
    if (way === 'dismissed' || way.startsWith('ended after')) {
      assert.deepEqual(shown(), ['b', 'playing'], way);
      await end();
    }
    assert.equal(shown()?.[0], 'c', way);
    assert.equal(played().includes('/clip/b'), !way.endsWith('can no longer be read'), way);
    announce.dismiss();
    await settle();
  }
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
