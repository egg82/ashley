// A chart's marks in a box of `w` by `h`: lines, bars or points. Series are told apart by colour and by shape: a
// line's dashes and markers, a bar's pattern.
import type { ChartData, Stop } from './chart';
import { xRange } from './chart';

export type Box = { left: number; top: number; w: number; h: number };
export type Place = { x: (at: number) => number; y: (value: number) => number; band: number };

const DASHES = [undefined, '7 4', '2 4', '10 4 2 4'];

export function placeIn(chart: ChartData, stops: Stop[], box: Box, lo: number, hi: number): Place {
  const y = (value: number) => box.top + box.h - ((value - lo) / (hi - lo)) * box.h;
  if (chart.x.type === 'category') {
    const band = box.w / stops.length;
    return { x: (at) => box.left + (at + 0.5) * band, y, band };
  }
  const [from, to] = xRange(chart, stops);
  return { x: (at) => box.left + ((at - from) / (to - from)) * box.w, y, band: 0 };
}

export function Marker({ series, x, y, r = 4 }: { series: number; x: number; y: number; r?: number }) {
  const cls = `chart-mark s${series}`;
  if (series === 1) return <rect class={cls} x={x - r * 0.9} y={y - r * 0.9} width={r * 1.8} height={r * 1.8} />;
  if (series === 2) return <path class={cls} d={`M${x} ${y - r * 1.25}L${x + r * 1.15} ${y + r * 0.8}H${x - r * 1.15}Z`} />;
  if (series === 3) return <path class={cls} d={`M${x} ${y - r * 1.3}L${x + r * 1.3} ${y}L${x} ${y + r * 1.3}L${x - r * 1.3} ${y}Z`} />;
  return <circle class={cls} cx={x} cy={y} r={r} />;
}

export function Pattern({ id, series }: { id: string; series: number }) {
  return (
    <pattern id={id} width="6" height="6" patternUnits="userSpaceOnUse">
      <rect class={`chart-fill s${series}`} width="6" height="6" />
      {series === 1 && <path class="chart-cut" d="M-1 1L1 -1M0 6L6 0M5 7L7 5" />}
      {series === 2 && <circle class="chart-dot" cx="3" cy="3" r="1.4" />}
      {series === 3 && <path class="chart-cut" d="M0 3H6M3 0V6" />}
    </pattern>
  );
}

function Bars({ chart, stops, place, uid }: { chart: ChartData; stops: Stop[]; place: Place; uid: string }) {
  const group = place.band * 0.76;
  const each = group / chart.series.length;
  const gap = Math.min(2, each / 4);
  const zero = place.y(0);
  return (
    <>
      <defs>{chart.series.map((_, i) => <Pattern key={i} id={`${uid}-${i}`} series={i} />)}</defs>
      {stops.flatMap((stop) => stop.values.map((values, i) => {
        const value = values[0];
        if (value === undefined || value === null) return null;
        const top = place.y(value);
        return (
          <rect key={`${stop.at}-${i}`} class="chart-bar" fill={`url(#${uid}-${i})`} x={place.x(stop.at) - group / 2 + i * each + gap / 2}
            y={Math.min(top, zero)} width={Math.max(1, each - gap)} height={Math.abs(zero - top)} rx={Math.min(2, each / 3)} />
        );
      }))}
    </>
  );
}

/** The unbroken stretches of one series: a missing value ends one, as does a category the series does not name. */
function stretches(chart: ChartData, stops: Stop[], i: number): [number, number][][] {
  const runs: [number, number][][] = [[]];
  for (const stop of stops) {
    const value = stop.values[i]![0];
    if (value === null || (value === undefined && chart.x.type === 'category')) runs.push([]);
    else if (value !== undefined) runs[runs.length - 1]!.push([stop.at, value]);
  }
  return runs.filter((r) => r.length);
}

function Lines({ chart, stops, place, r }: { chart: ChartData; stops: Stop[]; place: Place; r: number }) {
  return (
    <>
      {chart.series.map((series, i) => (
        <g key={series.name}>
          {stretches(chart, stops, i).map((run, n) => (
            <g key={n}>
              <path class={`chart-line s${i}`} stroke-dasharray={DASHES[i]} d={run.map(([at, v], k) => `${k ? 'L' : 'M'}${place.x(at)} ${place.y(v)}`).join('')} />
              {(run.length === 1 || series.points.length <= 40) && run.map(([at, v]) => <Marker key={at} series={i} x={place.x(at)} y={place.y(v)} r={r} />)}
            </g>
          ))}
        </g>
      ))}
    </>
  );
}

export function Marks({ chart, stops, place, uid, r = 4 }: { chart: ChartData; stops: Stop[]; place: Place; uid: string; r?: number }) {
  if (chart.type === 'bar') return <Bars chart={chart} stops={stops} place={place} uid={uid} />;
  if (chart.type === 'line') return <Lines chart={chart} stops={stops} place={place} r={r} />;
  return (
    <>
      {stops.flatMap((stop) => stop.values.flatMap((values, i) => values.map((value, k) => (
        value === null ? null : <Marker key={`${stop.at}-${i}-${k}`} series={i} x={place.x(stop.at)} y={place.y(value)} r={r} />
      ))))}
    </>
  );
}
