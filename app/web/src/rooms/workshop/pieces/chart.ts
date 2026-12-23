// A chart piece's body (`ashley.workshop.chart` states the shape and checks it) read into what is drawn: the stops a
// pointer or an arrow key can rest on, the y axis's range and each axis's ticks.
export type ChartData = {
  type: 'line' | 'bar' | 'scatter';
  x: { type: 'number' | 'time' | 'category'; label: string; unit?: string };
  y: { label: string; unit: string };
  series: { name: string; points: [number | string, number | null][] }[];
  note?: string;
  source?: string;
};

/** One place along x: `at` is its position (a number, a time in ms, or a category's order), `values` each series' y
 * values there, none when the series does not name this x, null where the value is missing. */
export type Stop = { at: number; name: string; values: (number | null)[][] };

export function chartOf(body: string): ChartData | null {
  try {
    const got = JSON.parse(body) as ChartData;
    const shaped = ['line', 'bar', 'scatter'].includes(got.type) && typeof got.x.label === 'string' && typeof got.y.label === 'string'
      && got.series.length > 0 && got.series.every((s) => typeof s.name === 'string' && s.points.every((p) => Array.isArray(p)));
    return shaped ? got : null;
  } catch {
    return null;
  }
}

/** A time written with no zone, read and shown as UTC so it stays as written wherever the page is. */
const millis = (x: string) => Date.parse(x.length === 10 ? `${x}T00:00Z` : `${x}Z`);

export function stopsOf(chart: ChartData): Stop[] {
  const order: (number | string)[] = [];
  const found = new Map<number, Stop>();
  chart.series.forEach((series, i) => {
    for (const [x, y] of series.points) {
      if (chart.x.type === 'category' && !order.includes(x)) order.push(x);
      const at = chart.x.type === 'number' ? (x as number) : chart.x.type === 'time' ? millis(x as string) : order.indexOf(x);
      const stop = found.get(at) ?? { at, name: xName(chart, x), values: chart.series.map(() => []) };
      stop.values[i]!.push(y);
      found.set(at, stop);
    }
  });
  return [...found.values()].sort((a, b) => a.at - b.at);
}

/** A number with its unit after it; a currency sign goes before the digits and % follows with no space. */
export function num(value: number, unit = ''): string {
  const say = (n: number) => new Intl.NumberFormat(undefined, { maximumSignificantDigits: 12 }).format(n);
  if (/^\p{Sc}$/u.test(unit)) return `${value < 0 ? '-' : ''}${unit}${say(Math.abs(value))}`;
  return unit ? `${say(value)}${unit === '%' ? '' : ' '}${unit}` : say(value);
}

const date = (ms: number, parts: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat(undefined, { timeZone: 'UTC', ...parts }).format(ms);

/** An x as the readout and the table say it, in full. */
function xName(chart: ChartData, x: number | string): string {
  if (chart.x.type === 'category') return String(x);
  if (chart.x.type === 'number') return num(x as number, chart.x.unit);
  const timed = String(x).length > 10;
  return date(millis(String(x)), { day: 'numeric', month: 'short', year: 'numeric', ...(timed ? { hour: '2-digit', minute: '2-digit' } : {}) });
}

export type Tick = { at: number; text: string };

/** The smallest of 1, 2 or 5 times a power of ten that is at least `raw`. */
function niceStep(raw: number): number {
  const power = 10 ** Math.floor(Math.log10(raw));
  return power * [1, 2, 5, 10].find((m) => m * power >= raw * (1 - 1e-9))!;
}

export function numberTicks(lo: number, hi: number, most: number): Tick[] {
  const step = niceStep((hi - lo) / most);
  const big = Math.max(Math.abs(lo), Math.abs(hi)) >= 10000;
  const format = new Intl.NumberFormat(undefined, big ? { notation: 'compact', maximumFractionDigits: 2 }
    : { maximumFractionDigits: Math.min(20, Math.max(0, -Math.floor(Math.log10(step)))) });
  const ticks: Tick[] = [];
  for (let i = Math.ceil(lo / step - 1e-9); i * step <= hi + step * 1e-9; i++) ticks.push({ at: i * step || 0, text: format.format(i * step || 0) });
  return ticks;
}

/** The y axis: its range on round numbers, and its ticks. A bar chart's range holds zero. */
export function yAxis(chart: ChartData): { lo: number; hi: number; ticks: Tick[] } {
  const all = chart.series.flatMap((s) => s.points.map((p) => p[1])).filter((y): y is number => y !== null);
  let lo = Math.min(...all, ...(chart.type === 'bar' ? [0] : []));
  let hi = Math.max(...all, ...(chart.type === 'bar' ? [0] : []));
  if (!all.length) [lo, hi] = [0, 1];
  if (lo === hi) {
    const room = Math.abs(lo) / 10 || 1;
    [lo, hi] = chart.type === 'bar' ? [0, 1] : [lo - room, hi + room];
  }
  const step = niceStep((hi - lo) / 4);
  lo = Math.floor(lo / step + 1e-9) * step || 0;
  hi = Math.ceil(hi / step - 1e-9) * step || 0;
  return { lo, hi, ticks: numberTicks(lo, hi, 4) };
}

const MINUTE = 60_000, HOUR = 60 * MINUTE, DAY = 24 * HOUR;
const SHORT = [MINUTE, 5 * MINUTE, 15 * MINUTE, 30 * MINUTE, HOUR, 2 * HOUR, 3 * HOUR, 6 * HOUR, 12 * HOUR, DAY, 2 * DAY, 7 * DAY, 14 * DAY];
/** 5 January 1970 was a Monday: weeks are counted from it. */
const MONDAY = 4 * DAY;

export function timeTicks(lo: number, hi: number, most: number): Tick[] {
  const step = SHORT.find((s) => (hi - lo) / s <= most);
  const ticks: Tick[] = [];
  if (step !== undefined) {
    const from = step >= 7 * DAY ? MONDAY : 0;
    for (let at = from + Math.ceil((lo - from) / step) * step; at <= hi; at += step) {
      const clock = step < DAY && at % DAY !== 0;
      ticks.push({ at, text: date(at, clock ? { hour: '2-digit', minute: '2-digit' } : { day: 'numeric', month: 'short' }) });
    }
    return ticks;
  }
  const months = (hi - lo) / (30.44 * DAY);
  const every = [1, 2, 3, 6].find((m) => months / m <= most) ?? 12 * niceStep(Math.max(1, months / 12 / most));
  const first = new Date(lo);
  for (let m = Math.floor((first.getUTCFullYear() * 12 + first.getUTCMonth()) / every) * every; ; m += every) {
    const at = Date.UTC(Math.floor(m / 12), m % 12, 1);
    if (at > hi) return ticks;
    if (at >= lo) ticks.push({ at, text: date(at, m % 12 === 0 ? { year: 'numeric' } : { month: 'short' }) });
  }
}

/** The x range of a number or time axis; one lone x gets room either side. */
export function xRange(chart: ChartData, stops: Stop[]): [number, number] {
  const lo = stops[0]?.at ?? 0;
  const hi = stops[stops.length - 1]?.at ?? 1;
  if (lo !== hi) return [lo, hi];
  const room = chart.x.type === 'time' ? DAY : Math.abs(lo) / 10 || 1;
  return [lo - room, hi + room];
}
