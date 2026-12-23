// A capture's channels drawn in one box: a row each, the time grid behind them and the cursors in front. Channels are told
// apart by their row and name.
import type { CaptureChannel } from '../../../api/captures';
import type { Span } from './capture';
import { across, logicShape, valueShape, type Across } from './captureShape';
import { num, numberTicks, type Tick } from './chart';

export type Row = { channel: CaptureChannel; index: number; top: number; height: number };
export type Cursors = { a: number | null; b: number | null };
export type Plan = { rows: Row[]; left: number; width: number; height: number; top: number };

/** A row's height, and how far down a value channel's trace starts, under its name and what is said of it. */
const ROW = 44, TALL = 148, HEAD = 40;
/** Room for the time axis's numbers, the last cursor flag and a broken end's mark. */
const AXIS = 24, RIGHT = 16;
/** The text size's widest digit, about, for fitting labels. */
const CHAR = 8;

const range = (c: CaptureChannel): [number, number] => {
  const [lo, hi] = [c.lowest ?? 0, c.highest ?? 1];
  const room = lo === hi ? Math.abs(lo) / 10 || 1 : 0;
  return [lo - room, hi + room];
};
const ticksOf = (c: CaptureChannel) => (c.lowest === null ? [] : numberTicks(...range(c), 3));

export function planOf(channels: CaptureChannel[], box: number): Plan {
  let at = AXIS;
  const rows = channels.map((channel, index) => {
    const height = channel.sort === 'logic' ? ROW : TALL;
    at += height;
    return { channel, index, top: at - height, height };
  });
  const said = Math.max(...channels.map((c) => (c.label ?? c.name).length * CHAR + 20), ...channels.flatMap(ticksOf).map((t) => t.text.length * CHAR + 30), 72);
  const left = Math.min(said, Math.max(84, Math.min(180, box * 0.28)));
  return { rows, left, width: Math.max(40, box - left - RIGHT), height: at + 4, top: AXIS };
}

export function rowAt(plan: Plan, y: number): Row {
  return plan.rows.find((r) => y < r.top + r.height) ?? plan.rows.at(-1)!;
}

function Logic({ row, held, x }: { row: Row; held: Span; x: Across }) {
  const s = logicShape(row.channel, held, x, row.top + 9, row.top + row.height - 9);
  return (
    <>
      <path class="cap-unsure" d={s.unsure} />
      <path class="cap-busy" d={s.busy} />
      <path class="cap-line loose" d={s.loose} />
      <path class="cap-line" d={s.line} />
      <path class="cap-steep" d={s.steep} />
    </>
  );
}

function Value({ row, held, x, plan }: { row: Row; held: Span; x: Across; plan: Plan }) {
  const [lo, hi] = range(row.channel);
  const top = row.top + HEAD + 6;
  const bottom = row.top + row.height - 10;
  const y = (v: number) => bottom - ((v - lo) / (hi - lo)) * (bottom - top);
  const s = valueShape(row.channel, held, x, y, top, bottom);
  return (
    <>
      <path class="cap-unsure" d={s.gaps} />
      {ticksOf(row.channel).map((t) => <path key={t.at} class={t.at === 0 ? 'chart-zero' : 'chart-grid'} d={`M${plan.left} ${y(t.at)}h${plan.width}`} />)}
      <path class="cap-line" d={s.line} />
      <path class="cap-steep round" d={s.tall} />
      <path class="cap-dots" d={s.dots} />
    </>
  );
}

function ValueTicks({ row, plan }: { row: Row; plan: Plan }) {
  const [lo, hi] = range(row.channel);
  const [top, bottom] = [row.top + HEAD + 6, row.top + row.height - 10];
  return <>{ticksOf(row.channel).map((t) => <text key={t.at} x={plan.left - 8} y={bottom - ((t.at - lo) / (hi - lo)) * (bottom - top) + 4.5} text-anchor="end">{t.text}</text>)}</>;
}

/** What a value channel's numbers are, said over its trace. */
export function valueSaid(c: CaptureChannel): string {
  const unit = c.unit === null ? 'unit not given' : c.unit_given ? `${c.unit}, a unit this piece gives` : c.unit;
  const all = c.lowest === null || c.highest === null ? 'no values' : `${num(c.lowest)} to ${num(c.highest)}`;
  return `${all} · ${unit}${c.missing ? ` · ${num(c.missing)} missing` : ''}`;
}

function Cursor({ at, name, plan, x }: { at: number | null; name: string; plan: Plan; x: (at: number) => number }) {
  if (at === null) return null;
  const px = x(at);
  if (px < plan.left - 1 || px > plan.left + plan.width + 1) return null;
  return (
    <g class="cap-cursor">
      <path d={`M${px} ${plan.top}V${plan.height}`} />
      <rect x={px - 8} y={plan.top - 2} width="16" height="16" rx="3" />
      <text x={px} y={plan.top + 10.5} text-anchor="middle">{name}</text>
    </g>
  );
}

export function CaptureMarks({ plan, view, held, ticks, cursors, broken, uid }: {
  plan: Plan; view: Span; held: Span; ticks: Tick[]; cursors: Cursors;
  /** Where the file breaks off, when it does. */
  broken: number | null;
  uid: string;
}) {
  const x = across(view, plan.left, plan.width);
  const end = plan.left + plan.width;
  const [from, to] = [Math.max(plan.left, x(held.start)) - 1, Math.min(end, x(held.end)) + 1];
  return (
    <svg width={end + RIGHT} height={plan.height} aria-hidden="true" style={{ '--unsure': `url(#${uid}-unsure)` }}>
      <defs>
        <clipPath id={`${uid}-held`}><rect x={from} y="0" width={Math.max(0, to - from)} height={plan.height} /></clipPath>
        <pattern id={`${uid}-unsure`} width="6" height="6" patternUnits="userSpaceOnUse"><path class="cap-hatch" d="M-1 1L1 -1M0 6L6 0M5 7L7 5" /></pattern>
      </defs>
      {ticks.map((t) => {
        const half = (t.text.length * CHAR) / 2;
        const px = x(t.at);
        return (
          <g key={t.at}>
            <path class="chart-grid" d={`M${px} ${plan.top}V${plan.height}`} />
            <text x={px} y="14" text-anchor={px + half > end + RIGHT ? 'end' : 'middle'}>{t.text}</text>
          </g>
        );
      })}
      {plan.rows.map((r) => <path key={r.index} class="chart-grid" d={`M0 ${r.top + r.height}H${end}`} />)}
      <g clip-path={`url(#${uid}-held)`}>
        {plan.rows.map((r) => (r.channel.sort === 'logic' ? <Logic key={r.index} row={r} held={held} x={x} /> : <Value key={r.index} row={r} held={held} x={x} plan={plan} />))}
      </g>
      {plan.rows.filter((r) => r.channel.sort === 'value').map((r) => <ValueTicks key={r.index} row={r} plan={plan} />)}
      {broken !== null && x(broken) <= end && (
        <g class="cap-broken">
          <rect x={x(broken)} y={plan.top} width={end + RIGHT - x(broken)} height={plan.height - plan.top} />
          <path d={`M${x(broken)} ${plan.top}V${plan.height}`} />
        </g>
      )}
      <Cursor at={cursors.a} name="A" plan={plan} x={x} />
      <Cursor at={cursors.b} name="B" plan={plan} x={x} />
    </svg>
  );
}
