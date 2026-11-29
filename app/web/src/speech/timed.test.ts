import assert from 'node:assert/strict';
import { afterEach, beforeEach, test } from 'node:test';
import type { VoiceLine } from '../api/types.ts';
import { playTimed } from './timed.ts';

class FakeBuffer extends EventTarget {
  mode = '';
  updating = false;
  appended: number[][] = [];
  appendBuffer(chunk: Uint8Array): void {
    assert.equal(this.updating, false, 'an append while the last is unfinished');
    this.appended.push([...chunk]);
    this.updating = true;
    queueMicrotask(() => {
      this.updating = false;
      this.dispatchEvent(new Event('updateend'));
    });
  }
}
class FakeMedia extends EventTarget {
  static made: FakeMedia[] = [];
  static supported = true;
  static isTypeSupported = (type: string) => FakeMedia.supported && type === 'audio/mpeg';
  readyState = 'closed';
  ended: string | boolean = false;
  buffer = new FakeBuffer();
  constructor() {
    super();
    FakeMedia.made.push(this);
  }
  addSourceBuffer = () => this.buffer;
  endOfStream(why?: string) {
    this.readyState = 'ended';
    this.ended = why ?? true;
  }
}
const g = globalThis as Record<string, unknown>;
const real = { fetch: g.fetch, MediaSource: g.MediaSource, URL: g.URL };
let asked: string[] = [];
let revoked: string[] = [];
const settle = () => new Promise((resolve) => setTimeout(resolve, 5));

const ndjson = (lines: VoiceLine[]) => lines.map((l) => JSON.stringify(l)).join('\n') + '\n';
const media: VoiceLine = { type: 'media', media_type: 'audio/mpeg' };
const audio = (...bytes: number[]): VoiceLine => ({ type: 'audio', audio_base64: Buffer.from(bytes).toString('base64') });
const span = (start: number, from: number): VoiceLine => ({ type: 'spans', spans: [{ start, end: start + 1, from_s: from, to_s: from + 0.1 }] });

function serve(body: string | null, status = 200): void {
  g.fetch = async (url: string) => {
    asked.push(url);
    return new Response(body, { status });
  };
}
function attacher(): { srcs: string[]; attach: (src: string) => void } {
  const srcs: string[] = [];
  return { srcs, attach: (src) => void srcs.push(src) };
}
beforeEach(() => {
  asked = [];
  revoked = [];
  FakeMedia.made = [];
  FakeMedia.supported = true;
  g.MediaSource = FakeMedia;
  g.URL = Object.assign(function (...args: ConstructorParameters<typeof URL>) { return new (real.URL as typeof URL)(...args); }, real.URL, {
    createObjectURL: () => 'blob:voice',
    revokeObjectURL: (u: string) => void revoked.push(u),
  });
});
afterEach(() => Object.assign(g, real));

test('the audio is appended in order into a MediaSource the element is pointed at, and spans are collected', async () => {
  serve(ndjson([media, audio(1, 2), span(0, 0), audio(3), span(1, 0.1)]));
  const { srcs, attach } = attacher();
  const timed = playTimed('/chat/1', attach);
  await settle();
  const made = FakeMedia.made[0]!;
  made.readyState = 'open';
  made.dispatchEvent(new Event('sourceopen'));
  await settle();
  assert.deepEqual(asked, ['/chat/1?timings=1']);
  assert.deepEqual(srcs, ['blob:voice']);
  assert.deepEqual(made.buffer.appended, [[1, 2], [3]]);
  assert.deepEqual(timed.spans.map((s) => s.start), [0, 1]);
  assert.equal(made.ended, true, 'the stream is closed once everything is appended');
});

test('a browser with no MediaSource plays the plain route at once, with no spans', () => {
  g.MediaSource = undefined;
  const { srcs, attach } = attacher();
  const timed = playTimed('/chat/1', attach);
  assert.deepEqual(srcs, ['/chat/1']);
  assert.deepEqual(timed.spans, []);
});

test('a browser that cannot buffer mpeg fetches the plain route only, once', async () => {
  FakeMedia.supported = false;
  serve(ndjson([media, audio(1)]));
  const { srcs, attach } = attacher();
  playTimed('/chat/1', attach);
  await settle();
  assert.deepEqual(srcs, ['/chat/1']);
  assert.deepEqual(asked, [], 'the timed route is never fetched, so nothing is synthesised for it');
});

test('a media type that turns out unbufferable plays a blob of what arrived, with no second fetch', async () => {
  serve(ndjson([{ type: 'media', media_type: 'audio/wav' }, audio(1, 2), span(0, 0), audio(3)]));
  const blobs: Blob[] = [];
  (g.URL as { createObjectURL: (b: Blob) => string }).createObjectURL = (b) => (blobs.push(b), 'blob:whole');
  const { srcs, attach } = attacher();
  playTimed('/chat/1', attach);
  await settle();
  assert.deepEqual(srcs, ['blob:whole']);
  assert.equal(asked.length, 1);
  assert.equal(blobs[0]!.type, 'audio/wav');
  assert.deepEqual([...new Uint8Array(await blobs[0]!.arrayBuffer())], [1, 2, 3]);
});

test('a route that fails, or answers with no timings, plays the plain route', async () => {
  for (const [body, status] of [[null, 503], ['not json', 200], [ndjson([audio(1)]), 200]] as const) {
    serve(body, status);
    const { srcs, attach } = attacher();
    playTimed('/chat/1', attach);
    await settle();
    assert.deepEqual(srcs, ['/chat/1'], `${status} ${body}`);
  }
});

test('a stream with audio and no spans lines gives no spans', async () => {
  serve(ndjson([media, audio(1), audio(2)]));
  const { attach } = attacher();
  const timed = playTimed('/chat/1', attach);
  await settle();
  FakeMedia.made[0]!.readyState = 'open';
  FakeMedia.made[0]!.dispatchEvent(new Event('sourceopen'));
  await settle();
  assert.deepEqual(timed.spans, []);
});

test('cancelled before the first line, nothing is attached, not even the plain route', async () => {
  serve(ndjson([media, audio(1)]));
  const { srcs, attach } = attacher();
  playTimed('/chat/1', attach).cancel();
  await settle();
  assert.deepEqual(srcs, []);
});

test('a route that already has a query takes timings after it', async () => {
  serve(null, 503);
  playTimed('/x?a=1', attacher().attach);
  await settle();
  assert.deepEqual(asked, ['/x?a=1&timings=1']);
});
