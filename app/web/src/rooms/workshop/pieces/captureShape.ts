// A capture's channels as SVG path data. Nothing in the answer is dropped for being narrower than a pixel: every change of
// level is a stroke the height of its row, and every stretch of samples reaches from its lowest to its highest.
import type { CaptureChannel } from '../../../api/captures';
import type { Span } from './capture';

/** Time to a place across, kept near the plot so a mark far outside it stays a number a path can hold. */
export type Across = (at: number) => number;

export function across(view: Span, left: number, width: number): Across {
  const per = width / (view.end - view.start);
  return (at) => Math.min(left + width + 20, Math.max(left - 20, left + (at - view.start) * per));
}

const rect = (a: number, b: number, top: number, bottom: number) => `M${a} ${top}H${b}V${bottom}H${a}Z`;

/** `line` holds a known level, `loose` an undriven one, `unsure` an unknown one; `steep` is a stroke at each change told,
 * and `busy` the stretch between the first and the last of several, whose levels the answer does not tell. Before a
 * channel's level is first told there is nothing. */
export type LogicShape = { line: string; loose: string; unsure: string; steep: string; busy: string };

export function logicShape(c: CaptureChannel, held: Span, x: Across, high: number, low: number): LogicShape {
  const out: LogicShape = { line: '', loose: '', unsure: '', steep: '', busy: '' };
  let from = x(held.start);
  let level = c.level_before;
  const hold = (to: number) => {
    if (level === null || to <= from) return;
    if (level === 'x') out.unsure += rect(from, to, high, low);
    else if (level === 'z') out.loose += `M${from} ${(high + low) / 2}H${to}`;
    else out.line += `M${from} ${level === '1' ? high : low}H${to}`;
  };
  for (const e of c.edges) {
    const [a, b] = [x(e.first_at), x(e.last_at)];
    hold(a);
    if (e.count > 0) out.steep += `M${a} ${high}V${low}`;
    if (e.count > 1 && b > a) {
      out.steep += `M${b} ${high}V${low}`;
      out.busy += rect(a, b, high, low);
    }
    [from, level] = [b, e.level_after];
  }
  hold(x(held.end));
  return out;
}

/** `line` joins samples, `tall` is each stretch from its lowest to its highest, `dots` the samples themselves where they
 * are far enough apart to see, `gaps` where samples are missing. */
export type ValueShape = { line: string; tall: string; dots: string; gaps: string };

export function valueShape(c: CaptureChannel, held: Span, x: Across, y: (value: number) => number, top: number, bottom: number): ValueShape {
  const out: ValueShape = { line: '', tall: '', dots: '', gaps: '' };
  let last: { at: number; value: number | null } | null = c.before && { at: c.before.at_time, value: c.before.sample };
  const join = (at: number, value: number | null) => {
    if (!last) return;
    const [a, b] = [x(last.at), x(at)];
    if (last.value === null || value === null) out.gaps += rect(a, Math.max(b, a + 1.5), top, bottom);
    else out.line += c.stepped ? `M${a} ${y(last.value)}H${b}V${y(value)}` : `M${a} ${y(last.value)}L${b} ${y(value)}`;
  };
  const apart = c.spreads.length < 2 ? Infinity : (x(c.spreads.at(-1)!.at_time) - x(c.spreads[0]!.at_time)) / (c.spreads.length - 1);
  for (const s of c.spreads) {
    join(s.at_time, s.first_value);
    if (s.lowest !== null && s.highest !== null) {
      const at = x(s.at_time);
      out.tall += s.lowest === s.highest ? `M${at} ${y(s.lowest)}h.01` : `M${at} ${y(s.lowest)}V${y(s.highest)}`;
      if (apart >= 12 && s.lowest === s.highest) out.dots += `M${at} ${y(s.lowest)}h.01`;
    }
    last = { at: s.at_time, value: s.last_value };
  }
  if (c.after) join(c.after.at_time, c.after.sample);
  else if (last && (last.value === null || c.stepped)) join(held.end, last.value);
  return out;
}
