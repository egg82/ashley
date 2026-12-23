// A capture's channels at its card's width, with the names beside them, two cursors and the keys and fingers that move the
// window. The window and the cursors are `CaptureView`'s; this asks it for others.
import { useId, useLayoutEffect, useRef, useState } from 'preact/hooks';
import type { CaptureChannel, CaptureShown } from '../../../api/captures';
import { apartText, beside, closest, heldOf, lengthOf, moved, nameOf, readingAt, snapped, timeAxis, wholeOf, whenText, zoomed } from './capture';
import type { Span } from './capture';
import { useGestures } from './captureGestures';
import { CaptureMarks, planOf, rowAt, valueSaid, type Cursors, type Row } from './CaptureMarks';

/** How near a tap or a click has to be to a change to rest on it. */
const REACH = { finger: 22, mouse: 10 };

export interface PlotState {
  view: Span;
  cursors: Cursors;
  /** The cursor a tap or an arrow key moves. */
  active: 'a' | 'b';
  /** The channel the arrow keys step along. */
  on: number;
}

interface Props {
  shown: CaptureShown;
  channels: CaptureChannel[];
  state: PlotState;
  waiting: boolean;
  /** `view` null is all of the capture. */
  go: (view: Span) => void;
  place: (at: number, on: number) => void;
  choose: (on: number) => void;
  clear: () => void;
  /** Told the plot's width in device pixels, the stretches worth asking for. */
  sized: (width: number) => void;
}

function useWidth(sized: (width: number) => void) {
  const frame = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  useLayoutEffect(() => {
    const el = frame.current!;
    const measure = () => {
      setWidth(el.clientWidth);
      sized(Math.ceil(el.clientWidth * (window.devicePixelRatio || 1)));
    };
    measure();
    const watch = new ResizeObserver(measure);
    watch.observe(el);
    return () => watch.disconnect();
  }, []);
  return { frame, width };
}

function Name({ row, left, width, reading, on }: { row: Row; left: number; width: number; reading: string | null; on: boolean }) {
  const { channel } = row;
  return (
    <div class={`cap-name${on ? ' on' : ''}${channel.sort === 'value' ? ' tall' : ''}`} style={{ top: row.top, width: left - 6 }}>
      <span title={channel.label ? `${channel.label} (${channel.name})` : channel.name}>{nameOf(channel)}</span>
      {reading !== null && <b>{reading}</b>}
      {channel.sort === 'value' && <span class="cap-said" style={{ left, width }}>{valueSaid(channel)}</span>}
    </div>
  );
}

function Readout({ shown, state, name }: { shown: CaptureShown; state: PlotState; name: string }) {
  const { a, b } = state.cursors;
  const unit = shown.time_unit;
  return (
    <p class="chart-readout" aria-live="polite">
      {a === null && b === null ? <span class="chart-across">{name}</span> : (
        <>
          {a !== null && <span class="chart-said"><b>A</b> {whenText(a, unit)}</span>}
          {b !== null && <span class="chart-said"><b>B</b> {whenText(b, unit)}</span>}
          {a !== null && b !== null && <span class="chart-said">{apartText(a, b, unit)} apart</span>}
          <span class="meta">{name}</span>
        </>
      )}
    </p>
  );
}

export function CapturePlot({ shown, channels, state, waiting, go, place, choose, clear, sized }: Props) {
  const uid = useId();
  const { frame, width } = useWidth(sized);
  const { view, cursors, active, on } = state;
  const [whole, held, least] = [wholeOf(shown), heldOf(shown), closest(shown)];
  const plan = planOf(channels, width);
  const per = lengthOf(view) / plan.width;
  const axis = timeAxis(view, shown.time_unit, Math.max(2, Math.floor(plan.width / 80)));
  const cursor = cursors[active] ?? cursors.a ?? cursors.b;
  /** Pointers move faster than the page draws, so each move starts from the last one asked for. */
  const latest = useRef(view);
  latest.current = view;
  const to = (next: Span) => { latest.current = next; go(next); };
  const zoom = (by: number, px: number) => to(zoomed(latest.current, by, latest.current.start + ((px - plan.left) / plan.width) * lengthOf(latest.current), whole, least));
  const step = (later: boolean) => {
    const at = cursor ?? (later ? view.start : view.end);
    const next = beside(channels[on]!, at, later);
    if (next !== undefined) place(next, on);
    if (next === undefined || next < view.start || next > view.end) {
      to(moved(view, next === undefined ? lengthOf(view) * (later ? 0.8 : -0.8) : next - (view.start + view.end) / 2, whole));
    }
  };
  const gestures = useGestures({
    drag: (by) => to(moved(latest.current, by * per, whole)),
    zoom,
    tap: (px, py, touch) => {
      const row = rowAt(plan, py);
      if (px < plan.left) return choose(row.index);
      const at = Math.min(whole.end, Math.max(whole.start, view.start + (px - plan.left) * per));
      place(snapped(row.channel, at, (touch ? REACH.finger : REACH.mouse) * per), row.index);
    },
  });
  const key = (e: KeyboardEvent) => {
    const middle = plan.left + plan.width / 2;
    const act = {
      ArrowRight: () => (e.shiftKey ? step(true) : to(moved(view, lengthOf(view) / 8, whole))),
      ArrowLeft: () => (e.shiftKey ? step(false) : to(moved(view, -lengthOf(view) / 8, whole))),
      ArrowDown: () => choose(Math.min(channels.length - 1, on + 1)),
      ArrowUp: () => choose(Math.max(0, on - 1)),
      '+': () => zoom(0.5, middle), '=': () => zoom(0.5, middle), '-': () => zoom(2, middle),
      Home: () => to(whole),
      Escape: cursor === null ? undefined : clear,
    }[e.key];
    if (!act || e.ctrlKey || e.metaKey || e.altKey) return;
    e.preventDefault();
    e.stopPropagation();
    act();
  };
  return (
    <>
      <div class="chart-plot cap-plot" ref={frame} tabIndex={0} role="group" aria-busy={waiting} onKeyDown={key} {...gestures}
        aria-label={`Trace of ${channels.length === 1 ? '1 channel' : `${channels.length} channels`}. Left and right arrow keys move along it, plus and minus zoom, up and down choose a channel, and Shift with left or right steps the cursor along its changes.`}>
        {width > 0 && (
          <>
            <CaptureMarks plan={plan} view={view} held={held} ticks={axis.ticks} cursors={cursors} broken={shown.state === 'damaged' ? shown.span_end : null} uid={uid} />
            {plan.rows.map((r) => (
              <Name key={r.index} row={r} left={plan.left} width={plan.width} on={r.index === on} reading={cursor === null ? null : readingAt(r.channel, cursor, held)} />
            ))}
          </>
        )}
      </div>
      <Readout shown={shown} state={state} name={axis.name} />
    </>
  );
}
