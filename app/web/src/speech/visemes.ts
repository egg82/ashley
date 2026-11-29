// Which mouth shape her voice makes at a moment: the character sounding at `currentTime`, found from the provider's
// character timings, and that character's shape from one table.
import type { VoiceSpan } from '../api/types';

/** The mouth shapes, each with the characters that make it; any other character (a space, a mark) is `rest`. */
export const VISEME_CHARS = {
  aa: 'a',
  ee: 'ei',
  oh: 'o',
  oo: 'uw',
  fv: 'fv',
  mbp: 'mbp',
  consonant: 'cdghjklnqrstxyz',
} as const;

export type Viseme = keyof typeof VISEME_CHARS | 'rest';

const SHAPE = new Map<string, Viseme>(
  (Object.entries(VISEME_CHARS) as [Viseme, string][]).flatMap(([viseme, chars]) =>
    Array.from(chars, (c): [string, Viseme] => [c, viseme]),
  ),
);

/** The shape of one character, whatever its case. */
export function visemeOf(char: string): Viseme {
  return SHAPE.get(char.toLowerCase()) ?? 'rest';
}

/** The index in `chars` of the character sounding at `t` seconds. Within the spans it is the span's; between two it
 * holds the earlier. Past the last span, the characters it did not cover are spread evenly over what is left of
 * `duration`, as is the whole text when there are no spans. `null` before there is anything to say (no duration yet). */
export function charAt(spans: readonly VoiceSpan[], count: number, t: number, duration: number): number | null {
  if (count === 0 || t < 0) return null;
  let lo = 0;
  let hi = spans.length;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (spans[mid]!.from_s <= t) lo = mid + 1;
    else hi = mid;
  }
  const last = spans[spans.length - 1];
  if (last !== undefined && (lo === 0 || lo < spans.length || t < last.to_s)) {
    return Math.min(spans[Math.max(lo - 1, 0)]!.start, count - 1);
  }
  const covered = last === undefined ? 0 : Math.min(last.end, count);
  const from = last?.to_s ?? 0;
  if (covered >= count) return null;
  if (!Number.isFinite(duration) || duration <= from) return null;
  const share = Math.min((t - from) / (duration - from), 1);
  return Math.min(covered + Math.floor(share * (count - covered)), count - 1);
}

/** The mouth shape at `t` seconds for text `chars` (one entry per code point, as `Array.from` splits it): from `spans`
 * where they reach, evenly paced over `duration` beyond them. */
export function visemeAt(spans: readonly VoiceSpan[], chars: readonly string[], t: number, duration: number): Viseme {
  const at = charAt(spans, chars.length, t, duration);
  return at === null ? 'rest' : visemeOf(chars[at]!);
}
