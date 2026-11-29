// The page's one `<audio>` element and the order its sources play in: a spoken turn (`voice.ts`) or an announcement's
// clip (`announce.ts`). One element cannot play two, so a source that arrives while another plays waits for it.
import { signal, type ReadonlySignal } from '@preact/signals';

/** Something that plays through the element. `ended` covers the element finishing and failing alike; `blocked` is the
 * browser refusing to start it, which frees the element for the next source. */
export interface Source {
  kind: 'turn' | 'clip';
  id: number | string;
  url: string;
  /** What is said, when the page holds it: a clip's line; a turn's is not carried to the page's player yet. */
  text: string | null;
  playing(): void;
  ended(): void;
  blocked(): void;
}

/** What plays now: its text and the element, so a reader can follow `currentTime`. */
export interface VoiceNow {
  kind: Source['kind'];
  id: Source['id'];
  text: string | null;
  element: HTMLAudioElement;
}

const now = signal<VoiceNow | null>(null);
export const voiceNow: ReadonlySignal<VoiceNow | null> = now;

let audio: HTMLAudioElement | null = null;
let active: Source | null = null;
const waiting: Source[] = [];

/** The page's element, made on first use. */
export function element(): HTMLAudioElement {
  audio ??= new Audio();
  return audio;
}

function release(): void {
  active = null;
  now.value = null;
  const next = waiting.shift();
  if (next !== undefined) start(next);
}

/** `source` is over: it is told, which may add a source to the line, and the next one starts. */
function finish(source: Source): void {
  active = null;
  now.value = null;
  source.ended();
  if (active === null) release();
}

function start(source: Source): void {
  const el = element();
  active = source;
  now.value = { kind: source.kind, id: source.id, text: source.text, element: el };
  el.onended = el.onerror = () => {
    if (active === source) finish(source);
  };
  el.onplaying = () => {
    if (active === source) source.playing();
  };
  el.src = source.url;
  void el.play()?.catch((error: unknown) => {
    if (active !== source) return;
    if (error instanceof DOMException && error.name === 'NotAllowedError') {
      release();
      source.blocked();
    } else finish(source);
  });
}

/** Plays `source` now, or after the sources ahead of it. */
export function play(source: Source): void {
  waiting.push(source);
  if (active === null) start(waiting.shift()!);
}

/** Takes `source` out of the line, and pauses the element unless another source is playing. */
export function stop(source: Source | null): void {
  const at = source === null ? -1 : waiting.indexOf(source);
  if (at >= 0) waiting.splice(at, 1);
  if (audio === null || (active !== null && active !== source)) return;
  audio.onended = audio.onerror = audio.onplaying = null;
  audio.pause();
  if (active !== null) release();
}

/** Plays a second of silence inside a tap, so the element may play others afterwards. Nothing is done while a source
 * plays: the element is unlocked already, and the silence would cut it off. */
export function unlock(silence: string): void {
  const el = element();
  if (active !== null) return;
  el.src = silence;
  void el.play()?.catch(() => undefined);
}
