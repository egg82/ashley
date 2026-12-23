// A capture's windows, times and readings (`ashley.api.capture_models` states what each field of the answer means): where
// a zoom or a drag goes, how a time is written in the unit the file states or without one, and what a channel is at a time.
import type { CaptureChannel, CaptureShown } from '../../../api/captures';
import { num, numberTicks } from './chart.ts';
import type { Tick } from './chart.ts';

export type Span = { start: number; end: number };
type Unit = CaptureShown['time_unit'];

/** All of the capture; one lone moment gets room either side. */
export function wholeOf({ span_start: start, span_end: end }: CaptureShown): Span {
  if (start < end) return { start, end };
  const room = Math.abs(start) / 10 || 1;
  return { start: start - room, end: end + room };
}

/** The stretch the answer's marks cover. */
export function heldOf(shown: CaptureShown): Span {
  return shown.window_start < shown.window_end ? { start: shown.window_start, end: shown.window_end } : wholeOf(shown);
}

export const lengthOf = (w: Span) => w.end - w.start;

/** The channel with the shortest pulse, and that pulse; null when no channel has one. */
export function shortest(channels: CaptureChannel[]): { index: number; at: number; width: number } | null {
  let best: { index: number; at: number; width: number } | null = null;
  channels.forEach(({ narrowest: n }, index) => {
    if (n && (!best || n.width < best.width)) best = { index, at: n.at_time, width: n.width };
  });
  return best;
}

/** The shortest window a zoom reaches: an eighth of the shortest pulse, or a ten-millionth of the capture if shorter, but
 * never so short that the numbers can't tell its ends apart. */
export function closest(shown: CaptureShown): number {
  const whole = wholeOf(shown);
  if (shown.time_unit === 'samples') return Math.min(8, lengthOf(whole));
  const pulse = shortest(shown.channels)?.width ?? Infinity;
  return Math.max(Math.min(lengthOf(whole) / 1e7, pulse / 8), Math.max(Math.abs(whole.start), Math.abs(whole.end)) * 1e-12);
}

/** `w` of length `length` from `start`, kept inside `whole`. */
function within(start: number, length: number, whole: Span): Span {
  if (length >= lengthOf(whole)) return whole;
  const from = Math.min(Math.max(start, whole.start), whole.end - length);
  return { start: from, end: Math.min(whole.end, from + length) };
}

/** `w` made `by` times as long, `at` staying where it is on the screen. */
export function zoomed(w: Span, by: number, at: number, whole: Span, least: number): Span {
  const length = Math.max(lengthOf(w) * by, Math.min(least, lengthOf(w)));
  return within(at - ((at - w.start) / lengthOf(w)) * length, length, whole);
}

export const moved = (w: Span, by: number, whole: Span): Span => within(w.start + by, lengthOf(w), whole);

/** A window with the stretch `at` for `width` in its middle fifth. */
export const around = (at: number, width: number, whole: Span): Span => within(at - width * 2, width * 5, whole);

const SECONDS: [number, string][] = [[1, 's'], [1e-3, 'ms'], [1e-6, 'µs'], [1e-9, 'ns'], [1e-12, 'ps']];
const scaleOf = (size: number) => SECONDS.find(([f]) => size >= f * (1 - 1e-9)) ?? (size === 0 ? SECONDS[0]! : SECONDS[4]!);

/** `t` to the nearest round number no coarser than `grain`; exact without one. */
function rounded(t: number, grain: number): number {
  if (!(grain > 0)) return t;
  const step = Math.floor(Math.log10(grain));
  return step < 0 ? Math.round(t * 10 ** -step) / 10 ** -step : Math.round(t / 10 ** step) * 10 ** step;
}

/** How long, in words. A file that states no unit gives a bare number, which the card says once. */
export function longText(t: number, unit: Unit, grain = 0): string {
  const at = rounded(t, unit === 'samples' ? Math.max(1, grain) : grain);
  if (unit === 's') {
    const [f, name] = scaleOf(Math.abs(at));
    return num(at / f, name);
  }
  return unit === 'samples' ? `${num(at)} ${at === 1 ? 'sample' : 'samples'}` : num(at);
}

/** How long from `a` to `b`, without the digits their subtraction makes up. */
export const apartText = (a: number, b: number, unit: Unit) => longText(Math.abs(b - a), unit, Math.max(Math.abs(a), Math.abs(b)) * 1e-14);

/** When, in words. */
export function whenText(t: number, unit: Unit, grain = 0): string {
  return unit === 'samples' ? `sample ${num(rounded(t, Math.max(1, grain)))}` : longText(t, unit, grain);
}

/** A window's ends, to a thousandth of its length. */
export const spanText = (w: Span, unit: Unit) => `${whenText(w.start, unit, lengthOf(w) / 1000)} to ${whenText(w.end, unit, lengthOf(w) / 1000)}`;

/** The time axis: its ticks, and its name with the unit. A window short beside its distance from zero counts from a
 * moment the name states, so no tick drops the digits that tell it from the next. */
export function timeAxis(w: Span, unit: Unit, most: number): { ticks: Tick[]; name: string } {
  const far = Math.max(Math.abs(w.start), Math.abs(w.end));
  const wide = unit === 's' ? scaleOf(far) : ([1, ''] as [number, string]);
  const offset = lengthOf(w) / far < (far / wide[0] >= 10000 ? 0.05 : 1e-4);
  const [f, scaled] = offset && unit === 's' ? scaleOf(lengthOf(w)) : wide;
  const grain = 10 ** Math.floor(Math.log10(lengthOf(w) / 10));
  const base = offset ? rounded(w.start, grain) : 0;
  const ticks = numberTicks((w.start - base) / f, (w.end - base) / f, most)
    .filter((t) => unit !== 'samples' || Number.isInteger(t.at)).map((t) => ({ at: base + t.at * f, text: t.text }));
  const named = unit === 's' ? `Time (${scaled})` : unit === 'samples' ? 'Sample' : 'Time, unit not given';
  return { ticks, name: offset ? `${named}, counted from ${whenText(base, unit)}` : named };
}

/** The moments a cursor rests on: a logic channel's changes, a value channel's samples. */
export function rests(c: CaptureChannel): number[] {
  if (c.sort === 'value') return c.spreads.map((s) => s.at_time);
  return c.edges.flatMap((e) => (e.count > 1 && e.last_at > e.first_at ? [e.first_at, e.last_at] : [e.first_at]));
}

/** The moment of `c` nearest `at` and no further than `reach`, else `at` itself. */
export function snapped(c: CaptureChannel, at: number, reach: number): number {
  let best = at, far = reach;
  for (const t of rests(c)) {
    if (Math.abs(t - at) <= far) [best, far] = [t, Math.abs(t - at)];
  }
  return best;
}

/** The next moment of `c` after `at`, or before it; undefined when the answer holds none. */
export function beside(c: CaptureChannel, at: number, later: boolean): number | undefined {
  const all = rests(c);
  return later ? all.find((t) => t > at) : all.filter((t) => t < at).at(-1);
}

const LEVELS: Record<string, string> = { x: 'unknown', z: 'undriven' };

function levelAt(c: CaptureChannel, at: number): string {
  let level = c.level_before;
  for (const e of c.edges) {
    if (at < e.first_at) break;
    if (at < e.last_at) return 'changing';
    level = e.level_after;
  }
  return level === null ? 'not known yet' : LEVELS[level] ?? level;
}

/** A value to a ten-thousandth of what its channel covers, so a zero crossing isn't told as a dozen decimals of noise. */
const told = (c: CaptureChannel, value: number) => rounded(value, ((c.highest ?? 0) - (c.lowest ?? 0)) / 10000) + 0;

function valueAt(c: CaptureChannel, at: number): string {
  const near = c.stepped ? c.spreads.filter((s) => s.at_time <= at).at(-1)
    : c.spreads.reduce<CaptureChannel['spreads'][number] | undefined>((a, s) => (a && Math.abs(a.at_time - at) <= Math.abs(s.at_time - at) ? a : s), undefined);
  if (!near) {
    if (!c.stepped) return 'between samples';
    return c.before ? (c.before.sample === null ? 'missing' : num(told(c, c.before.sample), c.unit ?? '')) : 'not known yet';
  }
  if (near.lowest === null || near.highest === null) return 'missing';
  const [low, high] = [told(c, near.lowest), told(c, near.highest)];
  return low === high ? num(low, c.unit ?? '') : `${num(low)} to ${num(high, c.unit ?? '')}`;
}

/** What `c` is at `at`, in words; null where the answer does not reach. */
export function readingAt(c: CaptureChannel, at: number, held: Span): string | null {
  if (at < held.start || at > held.end) return null;
  return c.sort === 'logic' ? levelAt(c, at) : valueAt(c, at);
}

export const nameOf = (c: CaptureChannel) => c.label ?? c.name;
