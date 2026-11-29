// Her voice from a route that sends `?timings=1`: the audio appended into a `MediaSource` on the page's element, so that
// `currentTime` is the clock, and the character spans collected as they arrive. Without a `MediaSource` for the media
// type, or when the route is not answering with timings, the element plays the plain route and pacing is even.
import type { VoiceLine, VoiceSpan } from '../api/types';

/** What a timed play hands back at once: spans fill in as the stream arrives, and `cancel` ends it. */
export interface Timed {
  spans: VoiceSpan[];
  cancel(): void;
}

function bytes(base64: string): Uint8Array<ArrayBuffer> {
  const raw = atob(base64);
  const out = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i);
  return out;
}

async function* lines(body: ReadableStream<Uint8Array>): AsyncGenerator<VoiceLine> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let rest = '';
  for (;;) {
    const { done, value } = await reader.read();
    rest += decoder.decode(value, { stream: !done });
    const parts = rest.split('\n');
    rest = parts.pop()!;
    for (const part of parts) if (part !== '') yield JSON.parse(part) as VoiceLine;
    if (done) break;
  }
  if (rest !== '') yield JSON.parse(rest) as VoiceLine;
}

/** Appends chunks one at a time, since a buffer takes an append only when its last has finished. */
function feeder(media: MediaSource, buffer: SourceBuffer): { add(chunk: Uint8Array<ArrayBuffer>): void; end(): void } {
  const waiting: Uint8Array<ArrayBuffer>[] = [];
  let ending = false;
  const pump = () => {
    if (buffer.updating || media.readyState !== 'open') return;
    const next = waiting.shift();
    if (next !== undefined) buffer.appendBuffer(next);
    else if (ending) media.endOfStream();
  };
  buffer.addEventListener('updateend', pump);
  return {
    add: (chunk) => {
      waiting.push(chunk);
      pump();
    },
    end: () => {
      ending = true;
      pump();
    },
  };
}

function withTimings(url: string): string {
  return `${url}${url.includes('?') ? '&' : '?'}timings=1`;
}

/** Whether the timed route was taken: false when it answered without timings or with a media type the browser can't buffer. */
async function stream(url: string, attach: (src: string) => void, timed: Timed, signal: AbortSignal): Promise<boolean> {
  const response = await fetch(withTimings(url), { signal });
  if (!response.ok || response.body === null) return false;
  const reader = lines(response.body);
  const head = (await reader.next()).value;
  if (head?.type !== 'media' || !MediaSource.isTypeSupported(head.media_type)) {
    void reader.return(undefined);
    return false;
  }
  const media = new MediaSource();
  const objectUrl = URL.createObjectURL(media);
  signal.addEventListener('abort', () => URL.revokeObjectURL(objectUrl));
  const opened = new Promise<void>((resolve) => media.addEventListener('sourceopen', () => resolve(), { once: true }));
  if (signal.aborted) return true;
  attach(objectUrl);
  await opened;
  const buffer = media.addSourceBuffer(head.media_type);
  buffer.mode = 'sequence';
  const feed = feeder(media, buffer);
  try {
    for await (const line of reader) {
      if (line.type === 'audio') feed.add(bytes(line.audio_base64));
      else if (line.type === 'spans') timed.spans.push(...line.spans);
    }
    feed.end();
  } catch (error) {
    if (media.readyState === 'open') media.endOfStream('network');
    if (!signal.aborted) throw error;
  }
  return true;
}

/** Starts the voice at `url`: `attach` is called once with what the element should play, which is a `MediaSource`
 * fed from the timed route, or `url` itself when the browser can't take that. The returned spans fill in as the audio
 * arrives and stay empty for the plain route, whose pacing is even. */
export function playTimed(url: string, attach: (src: string) => void): Timed {
  const control = new AbortController();
  const timed: Timed = { spans: [], cancel: () => control.abort() };
  if (typeof MediaSource === 'undefined') {
    attach(url);
    return timed;
  }
  let attached = false;
  const once = (src: string) => {
    attached = true;
    attach(src);
  };
  stream(url, once, timed, control.signal)
    .then((timedPlay) => {
      if (!timedPlay && !control.signal.aborted) attach(url);
    })
    .catch(() => {
      if (!attached && !control.signal.aborted) attach(url);
    });
  return timed;
}
