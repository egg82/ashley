// What she announces to this screen over its live feed (`LiveAnnounce`: on the kiosk when someone is home, on a person's
// page while they are away): her voice played from the clip and its line shown while it plays, then for a few seconds
// more. Only a page in the foreground takes one. They take turns in the order they arrived: the next starts when the
// one playing ends, is dismissed or can't be played, and at once over one that only lingers. A play the browser refuses
// shows a play control instead, as her spoken replies do (`voice.ts`), and gives way to the next: nobody may be there to
// tap it, and nothing else would ever end it. A waiting one's line is read when its turn comes, so a clip past its
// retention by then is left out. It plays through the page's one element (`player.ts`), after a spoken reply that is
// playing, never over it.
import { signal, type ReadonlySignal } from '@preact/signals';
import { clipVoiceUrl, getClipLine } from '../api/speech';
import { play as playSource, stop, type Source } from './player';

/** `playing`: her voice is playing or about to; `blocked`: the browser refused to start it, so a control plays it on a
 * tap; `said`: it finished, and the line stays until `LINGER_MS` has passed. */
export interface Announcement {
  clip: string;
  line: string;
  phase: 'playing' | 'blocked' | 'said';
}

export const LINGER_MS = 8000;

const current = signal<Announcement | null>(null);
export const announcement: ReadonlySignal<Announcement | null> = current;
let source: Source | null = null;
let linger: ReturnType<typeof setTimeout> | undefined;
const waiting: string[] = [];
let reading: string | null = null;

function showing(clip: string): boolean {
  return current.value?.clip === clip;
}

function playingNow(): boolean {
  return current.value?.phase === 'playing';
}

function said(clip: string): void {
  if (!showing(clip)) return;
  current.value = { ...current.value!, phase: 'said' };
  linger = setTimeout(() => {
    if (showing(clip)) current.value = null;
  }, LINGER_MS);
  void next();
}

function play(clip: string, line: string): void {
  if (source !== null) stop(source);
  const mine: Source = {
    kind: 'clip', id: clip, url: clipVoiceUrl(clip), text: line,
    playing: () => undefined,
    ended: () => said(clip),
    blocked: () => {
      if (!showing(clip)) return;
      current.value = { ...current.value!, phase: 'blocked' };
      void next();
    },
  };
  source = mine;
  playSource(mine);
}

/** Shows and plays the first waiting clip whose line can be read, unless one is playing. */
async function next(): Promise<void> {
  if (reading !== null || playingNow()) return;
  const clip = waiting.shift();
  if (clip === undefined) return;
  reading = clip;
  let line: string | null = null;
  try {
    line = (await getClipLine(clip)).line;
  } catch {
    // Past its retention or unreachable: left out.
  }
  reading = null;
  if (line === null) return next();
  // A tap on the blocked one's control during the read has it playing again.
  if (playingNow()) {
    waiting.unshift(clip);
    return;
  }
  clearTimeout(linger);
  current.value = { clip, line, phase: 'playing' };
  play(clip, line);
}

/** The feed named clip `clip`: it takes its turn when the page is in the foreground, since an announcement is for
 * whoever is looking now. A clip already showing or waiting is not taken twice. */
export async function announced(clip: string): Promise<void> {
  if (document.visibilityState !== 'visible') return;
  if (showing(clip) || reading === clip || waiting.includes(clip)) return;
  waiting.push(clip);
  await next();
}

/** Plays the announcement whose play the browser refused, from a tap on its control. */
export function playAnnouncement(): void {
  const shown = current.value;
  if (shown?.phase !== 'blocked') return;
  current.value = { ...shown, phase: 'playing' };
  play(shown.clip, shown.line);
}

/** Stops her voice and takes the line away, from a tap on its control; a waiting one then starts. */
export function dismiss(): void {
  clearTimeout(linger);
  current.value = null;
  stop(source);
  source = null;
  void next();
}
