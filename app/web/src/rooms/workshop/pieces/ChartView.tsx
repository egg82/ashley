// A chart piece drawn at its card's width, with the values under the pointer, the finger or the arrow keys, and its
// data as a table, folded. `ChartThumb` draws the same marks small, without axes.
import { useId, useLayoutEffect, useRef, useState } from 'preact/hooks';
import { chartOf, num, numberTicks, stopsOf, timeTicks, xRange, yAxis } from './chart';
import type { ChartData, Stop, Tick } from './chart';
import { Marker, Marks, placeIn } from './ChartMarks';
import type { Box, Place } from './ChartMarks';

/** One thing the pointer can rest on: a stop's every series, or, on a scatter, one point. */
type Rest = { stop: Stop; said: { series: number; value: number | null }[] };

/** The text size's widest digit, about, for fitting axis labels. */
const CHAR = 8;

function restsOf(chart: ChartData, stops: Stop[]): Rest[] {
  if (chart.type === 'scatter') {
    return stops.flatMap((stop) => stop.values.flatMap((values, series) => (
      values.filter((v) => v !== null).map((value) => ({ stop, said: [{ series, value }] })))));
  }
  return stops.map((stop) => ({ stop, said: stop.values.map((v, series) => ({ series, value: v[0] ?? null })) }));
}

function nearest(rests: Rest[], place: Place, scatter: boolean, px: number, py: number): number {
  const far = (rest: Rest) => {
    const dx = place.x(rest.stop.at) - px;
    return scatter ? Math.hypot(dx, place.y(rest.said[0]!.value!) - py) : Math.abs(dx);
  };
  return rests.reduce((best, rest, i) => (far(rest) < far(rests[best]!) ? i : best), 0);
}

function Swatch({ chart, series }: { chart: ChartData; series: number }) {
  const uid = useId();
  const one = { ...chart, series: chart.series.map((s, i) => ({ ...s, points: i === series ? s.points : [] })) };
  if (chart.type === 'bar') {
    const stop: Stop = { at: 0, name: '', values: chart.series.map((_, i) => (i === series ? [1] : [])) };
    return (
      <svg class="chart-swatch" viewBox="0 0 24 14" aria-hidden="true">
        <Marks chart={one} stops={[stop]} uid={uid} place={{ x: () => 12, y: (v) => 13 - v * 12, band: 18 * chart.series.length }} />
      </svg>
    );
  }
  return (
    <svg class="chart-swatch" viewBox="0 0 24 14" aria-hidden="true">
      {chart.type === 'line' && <path class={`chart-line s${series}`} stroke-dasharray={[undefined, '7 4', '2 4', '10 4 2 4'][series]} d="M0 7H24" />}
      <Marker series={series} x={12} y={7} />
    </svg>
  );
}

function xTicks(chart: ChartData, stops: Stop[], box: Box): Tick[] {
  if (chart.x.type === 'category') {
    const every = Math.ceil((Math.min(12, Math.max(...stops.map((s) => s.name.length))) * CHAR + 8) / (box.w / stops.length));
    const room = Math.max(3, Math.floor((box.w / stops.length) * every / CHAR) - 1);
    return stops.filter((_, i) => i % every === 0)
      .map((s) => ({ at: s.at, text: s.name.length > room ? `${s.name.slice(0, room - 1)}…` : s.name }));
  }
  const [lo, hi] = xRange(chart, stops);
  const most = Math.max(2, Math.floor(box.w / 80));
  return chart.x.type === 'time' ? timeTicks(lo, hi, most) : numberTicks(lo, hi, most);
}

function Axes({ box, place, x, y }: { box: Box; place: Place; x: Tick[]; y: Tick[] }) {
  return (
    <>
      {y.map((t) => (
        <g key={t.at}>
          <path class={t.at === 0 ? 'chart-zero' : 'chart-grid'} d={`M${box.left} ${place.y(t.at)}h${box.w}`} />
          <text x={box.left - 8} y={place.y(t.at) + 4.5} text-anchor="end">{t.text}</text>
        </g>
      ))}
      {x.map((t) => {
        const at = place.x(t.at);
        const half = (t.text.length * CHAR) / 2;
        const anchor = at - half < 0 ? 'start' : at + half > box.left + box.w + 12 ? 'end' : 'middle';
        return <text key={t.at} x={at} y={box.top + box.h + 20} text-anchor={anchor}>{t.text}</text>;
      })}
    </>
  );
}

const axisName = (axis: { label: string; unit: string }) => (axis.unit ? `${axis.label} (${axis.unit})` : axis.label);

function Readout({ chart, rest }: { chart: ChartData; rest: Rest | undefined }) {
  return (
    <p class="chart-readout" aria-live="polite">
      {!rest ? <span class="chart-across">{axisName(chart.x)}</span> : (
        <>
          <b>{rest.stop.name}</b>
          {rest.said.map(({ series, value }) => (
            <span key={series} class="chart-said">
              {chart.series.length > 1 && <Swatch chart={chart} series={series} />}
              {chart.series.length > 1 && `${chart.series[series]!.name} `}
              {value === null ? <span class="chart-none">no value</span> : num(value, chart.y.unit)}
            </span>
          ))}
        </>
      )}
    </p>
  );
}

function Plot({ chart, stops }: { chart: ChartData; stops: Stop[] }) {
  const frame = useRef<HTMLDivElement>(null);
  const uid = useId();
  const [width, setWidth] = useState(0);
  const [on, setOn] = useState<number | null>(null);
  useLayoutEffect(() => {
    const el = frame.current!;
    const measure = () => setWidth(el.clientWidth);
    measure();
    const watch = new ResizeObserver(measure);
    watch.observe(el);
    return () => watch.disconnect();
  }, []);
  const axis = yAxis(chart);
  const height = Math.round(Math.min(340, Math.max(220, width * 0.5)));
  const left = Math.max(...axis.ticks.map((t) => t.text.length)) * CHAR + 18;
  const box: Box = { left, top: 10, w: Math.max(40, width - left - 14), h: height - 40 };
  const place = placeIn(chart, stops, box, axis.lo, axis.hi);
  const rests = restsOf(chart, stops);
  const rest = on === null ? undefined : rests[on];
  const point = (e: PointerEvent) => {
    const from = frame.current!.getBoundingClientRect();
    if (rests.length) setOn(nearest(rests, place, chart.type === 'scatter', e.clientX - from.left, e.clientY - from.top));
  };
  const key = (e: KeyboardEvent) => {
    const last = rests.length - 1;
    const to = { ArrowRight: on === null ? 0 : on + 1, ArrowLeft: on === null ? last : on - 1, Home: 0, End: last, Escape: null }[e.key];
    if (to === undefined || (e.key === 'Escape' && on === null)) return;
    e.preventDefault();
    e.stopPropagation();
    setOn(to === null ? null : Math.min(last, Math.max(0, to)));
  };
  return (
    <>
      <div class="chart-plot" ref={frame} tabIndex={0} role="group" onKeyDown={key} onPointerDown={point} onPointerMove={point}
        onPointerLeave={(e) => { if (e.pointerType === 'mouse') setOn(null); }}
        aria-label={`${chart.type} chart of ${axisName(chart.y)} by ${axisName(chart.x)}. Left and right arrow keys read the values.`}>
        {width > 0 && (
          <svg width={width} height={height} aria-hidden="true">
            <Axes box={box} place={place} x={xTicks(chart, stops, box)} y={axis.ticks} />
            {rest && chart.type === 'bar' && <rect class="chart-band" x={place.x(rest.stop.at) - place.band / 2} y={box.top} width={place.band} height={box.h} />}
            {rest && chart.type !== 'bar' && <path class="chart-cross" d={`M${place.x(rest.stop.at)} ${box.top}v${box.h}`} />}
            <Marks chart={chart} stops={stops} place={place} uid={uid} />
            {rest && chart.type !== 'bar' && rest.said.map(({ series, value }) => (
              value !== null && <Marker key={series} series={series} x={place.x(rest.stop.at)} y={place.y(value)} r={6} />
            ))}
          </svg>
        )}
      </div>
      <Readout chart={chart} rest={rest} />
    </>
  );
}

function Data({ chart, stops }: { chart: ChartData; stops: Stop[] }) {
  return (
    <details class="chart-data">
      <summary>Data</summary>
      <div class="chart-scroll">
        <table>
          <thead>
            <tr><th scope="col">{axisName(chart.x)}</th>{chart.series.map((s) => <th key={s.name} scope="col">{chart.series.length > 1 ? s.name : axisName(chart.y)}</th>)}</tr>
          </thead>
          <tbody>
            {stops.map((stop) => (
              <tr key={stop.at}>
                <th scope="row">{stop.name}</th>
                {stop.values.map((values, i) => (
                  <td key={i}>
                    {values.some((v) => v !== null) ? values.map((v) => (v === null ? 'no value' : num(v))).join(', ')
                      : <><span aria-hidden="true">—</span><span class="chart-sr">no value</span></>}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {chart.series.length > 1 && chart.y.unit && <p class="meta">{axisName(chart.y)}</p>}
    </details>
  );
}

export function ChartView({ body }: { body: string }) {
  if (!body.trim()) return <div class="pbody"><span class="meta">Empty. Edit to write in it.</span></div>;
  const chart = chartOf(body);
  if (!chart) return <div class="pbody plain"><p>{body}</p></div>;
  const stops = stopsOf(chart);
  return (
    <figure class="chart">
      <div class="chart-top">
        <span class="chart-up">{axisName(chart.y)}</span>
        {chart.series.length > 1 && (
          <ul class="chart-legend">
            {chart.series.map((s, i) => <li key={s.name}><Swatch chart={chart} series={i} />{s.name}</li>)}
          </ul>
        )}
      </div>
      <Plot key={body} chart={chart} stops={stops} />
      {(chart.note || chart.source) && (
        <figcaption>
          {chart.note && <span>{chart.note}</span>}
          {chart.source && <span class="meta">Source: {chart.source}</span>}
        </figcaption>
      )}
      <Data chart={chart} stops={stops} />
    </figure>
  );
}

export function ChartThumb({ body }: { body: string }) {
  const uid = useId();
  const chart = chartOf(body);
  if (!chart) return null;
  const stops = stopsOf(chart);
  const axis = yAxis(chart);
  const box: Box = { left: 8, top: 8, w: 184, h: 88 };
  const place = placeIn(chart, stops, box, axis.lo, axis.hi);
  return (
    <svg class="chart-thumb" viewBox="0 0 200 104" aria-hidden="true">
      <path class="chart-zero" d={`M${box.left} ${place.y(Math.max(axis.lo, Math.min(0, axis.hi)))}h${box.w}`} />
      <Marks chart={chart} stops={stops} place={place} uid={uid} r={2.5} />
    </svg>
  );
}
