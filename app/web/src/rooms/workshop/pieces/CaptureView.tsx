// A capture piece: the logic trace or waveform in a file piece, as the server reduces it to the window on screen
// (`captures.ts`). A zoom or a drag moves the picture held at once and asks for the new window when it settles
// (`captureAsk.ts`). It asks nothing until it has been on screen, and nothing under its own large view. A look is given its
// answer with the page (`Captured`), and draws it without the controls.
import { useContext, useEffect, useRef, useState } from 'preact/hooks';
import { getCapture, type CaptureChannel, type CaptureShown } from '../../../api/captures';
import type { BenchPiece } from '../../../api/types';
import { around, closest, heldOf, lengthOf, longText, moved, nameOf, shortest, spanText, wholeOf, whenText, zoomed, type Span } from './capture';
import { asker, type Asker } from './captureAsk';
import { CapturePlot, type PlotState } from './CapturePlot';
import { num } from './chart';
import { Captured, Covered, Photographed } from './plan';
import { useSeen } from './useSeen';

/** The most stretches the route takes (`max_buckets` in `captures.json`). */
const MOST = 2000;
/** How many channels a card opens with. */
const FEW = 8;

type Trouble = Exclude<CaptureShown['state'], 'shown' | 'empty' | 'damaged'> | 'away' | 'removed';
const TROUBLE: Record<Trouble, { said: string; again: boolean }> = {
  unread: { said: "That file isn't a capture this can read. It reads VCD, the CSV sigrok writes, and Keysight's XY CSV.", again: false },
  too_large: { said: 'That file is too large to draw.', again: false },
  too_slow: { said: 'Reading that file took too long. Nothing was drawn from it.', again: true },
  gone: { said: "The file this shows isn't here any more.", again: false },
  unreachable: { said: "Can't reach the file.", again: true },
  away: { said: "Can't reach Ashley.", again: true },
  removed: { said: "This capture isn't here any more.", again: false },
};
const drawable = (got: CaptureShown) => got.state === 'shown' || got.state === 'empty' || got.state === 'damaged';

const MADE: Record<NonNullable<CaptureShown['made_as']>, string> = { vcd: 'VCD', sigrok_csv: 'sigrok CSV', xy_csv: 'Keysight CSV' };

const counted = (n: number, one: string) => `${num(n)} ${n === 1 ? one : `${one}s`}`;

/** What the file does not say, holds back or broke off at, each in a line of its own. */
function notesOf(shown: CaptureShown): string[] {
  const { time_unit: unit, channels } = shown;
  const lone = shown.span_start === shown.span_end;
  return [
    shown.state === 'damaged' && (lone ? 'The file breaks off before it says anything that can be drawn.'
      : `The file breaks off after ${whenText(shown.span_end, unit)}. This is what came before.`),
    unit === null && "The file doesn't say what unit its times are in.",
    unit === 'samples' && "The file doesn't say how fast it was sampled, so times are sample numbers.",
    shown.time_given && "The file doesn't say how fast it was sampled. Times come from the rate this piece gives.",
    shown.left_out > 0 && `${counted(shown.left_out, 'channel')} in the file ${shown.left_out === 1 ? 'is' : 'are'} not shown.`,
    shown.state === 'empty' && (channels.length ? `It names ${counted(channels.length, 'channel')} and holds no samples.` : 'It holds no samples.'),
  ].filter((s): s is string => typeof s === 'string');
}

function Summary({ shown }: { shown: CaptureShown }) {
  const drawn = shown.span_start < shown.span_end;
  const notes = notesOf(shown);
  return (
    <>
      <div class="chart-top">
        <span class="chart-up">
          {[counted(shown.channels.length, 'channel'), drawn && longText(shown.span_end - shown.span_start, shown.time_unit), shown.made_as && MADE[shown.made_as]].filter(Boolean).join(' · ')}
        </span>
      </div>
      {notes.length > 0 && <ul class="cap-notes">{notes.map((n) => <li key={n}><span class="unk">{n}</span></li>)}</ul>}
    </>
  );
}

function Channels({ shown, open, show }: { shown: CaptureShown; open: boolean; show: ((index: number) => void) | null }) {
  const pulse = (c: CaptureChannel, i: number) => {
    if (!c.narrowest) return <><span aria-hidden="true">—</span><span class="chart-sr">none</span></>;
    const text = `${longText(c.narrowest.width, shown.time_unit)} at ${whenText(c.narrowest.at_time, shown.time_unit)}`;
    return show ? <button class="btn sm" type="button" onClick={() => show(i)}>{text}</button> : text;
  };
  return (
    <details class="chart-data" open={open}>
      <summary>Channels</summary>
      <div class="chart-scroll cap-scroll">
        <table>
          <thead><tr><th scope="col">Channel</th><th scope="col">In all</th><th scope="col">Shortest pulse</th></tr></thead>
          <tbody>
            {shown.channels.map((c, i) => (
              <tr key={c.name + i}>
                <th scope="row">{nameOf(c)}{c.label && <span class="meta"> {c.name} in the file</span>}</th>
                <td>
                  {c.sort === 'logic' ? counted(c.change_count, 'change') : c.lowest === null || c.highest === null ? 'no values' : `${num(c.lowest)} to ${num(c.highest, c.unit ?? '')}`}
                  {c.sort === 'value' && c.unit === null && <span class="meta"> unit not given</span>}
                  {c.unit_given && <span class="meta"> unit from this piece</span>}
                  {c.missing > 0 && <span class="meta"> {num(c.missing)} missing</span>}
                </td>
                <td>{pulse(c, i)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

function Tools({ shown, state, waiting, go, jump, choose, clear }: {
  shown: CaptureShown; state: PlotState; waiting: boolean; go: (w: Span) => void; jump: () => void;
  choose: (active: 'a' | 'b') => void; clear: () => void;
}) {
  const { view, cursors, active } = state;
  const whole = wholeOf(shown);
  const least = closest(shown);
  const middle = (view.start + view.end) / 2;
  const all = lengthOf(view) >= lengthOf(whole);
  const button = (label: string, text: string, off: boolean, act: () => void) => (
    <button class="btn" type="button" aria-label={label} title={label} aria-disabled={off} onClick={() => { if (!off) act(); }}>{text}</button>
  );
  return (
    <div class="cap-tools">
      <div class="cap-set">
        {button('Zoom in', '+', lengthOf(view) <= least, () => go(zoomed(view, 0.5, middle, whole, least)))}
        {button('Zoom out', '−', all, () => go(zoomed(view, 2, middle, whole, least)))}
        {button('Earlier', '‹', view.start <= whole.start, () => go(moved(view, -lengthOf(view) / 2, whole)))}
        {button('Later', '›', view.end >= whole.end, () => go(moved(view, lengthOf(view) / 2, whole)))}
        {button('Show all of it', 'All', all, () => go(whole))}
      </div>
      <div class="cap-set">
        <div class="seg" role="group" aria-label="The cursor a tap places">
          {(['a', 'b'] as const).map((c) => (
            <button key={c} type="button" aria-pressed={active === c} aria-label={`Cursor ${c.toUpperCase()}`} onClick={() => choose(c)}>{c.toUpperCase()}</button>
          ))}
        </div>
        {(cursors.a !== null || cursors.b !== null) && <button class="btn" type="button" onClick={clear}>Clear</button>}
        {shortest(shown.channels) && <button class="btn" type="button" onClick={jump}>Shortest pulse</button>}
      </div>
      <p class="cap-where meta" role="status">{all ? 'All of it' : spanText(view, shown.time_unit)}{waiting && ' · reading…'}</p>
    </div>
  );
}

/** Where the window lies in the whole capture. */
function Track({ view, whole }: { view: Span; whole: Span }) {
  const share = (n: number) => `${(n / lengthOf(whole)) * 100}%`;
  return <div class="cap-track" aria-hidden="true"><i style={{ left: share(view.start - whole.start), width: share(lengthOf(view)) }} /></div>;
}

const START: Omit<PlotState, 'view'> = { cursors: { a: null, b: null }, active: 'a', on: 0 };

function Drawn({ shown, waiting, ask, sized }: {
  shown: CaptureShown; waiting: boolean;
  /** Null where the page has no session to ask with, and nothing moves. */
  ask: ((view: Span | null) => void) | null;
  sized: (width: number) => void;
}) {
  const whole = wholeOf(shown);
  const [state, setState] = useState<PlotState>({ ...START, view: heldOf(shown) });
  const [every, setEvery] = useState(!ask);
  const channels = every ? shown.channels : shown.channels.slice(0, FEW);
  const set = (part: Partial<PlotState>) => setState((s) => ({ ...s, ...part }));
  /** The window last gone to, which a fast drag passes before the page draws it. */
  const at = useRef(state.view);
  const go = (view: Span) => {
    if (!ask || (view.start === at.current.start && view.end === at.current.end)) return;
    at.current = view;
    set({ view });
    ask(lengthOf(view) >= lengthOf(whole) ? null : view);
  };
  const place = (to: number, on: number) => setState((s) => {
    const cursors = { ...s.cursors, [s.active]: to };
    return { ...s, on, cursors, active: s.active === 'a' && s.cursors.b === null && s.cursors.a === null ? 'b' : s.active };
  });
  const jump = (index: number) => {
    const { at_time: from, width } = shown.channels[index]!.narrowest!;
    if (index >= FEW) setEvery(true);
    go(around(from, width, whole));
    set({ on: index, cursors: { a: from, b: from + width } });
  };
  const clear = () => set({ cursors: START.cursors, active: 'a' });
  if (!shown.channels.length || shown.state === 'empty') return null;
  return (
    <>
      {ask && <Tools shown={shown} state={state} waiting={waiting} go={go} jump={() => jump(shortest(shown.channels)!.index)} choose={(active) => set({ active })} clear={clear} />}
      <CapturePlot shown={shown} channels={channels} state={state} waiting={waiting} go={go} place={place} choose={(on) => set({ on })} clear={clear} sized={sized} />
      {ask && <Track view={state.view} whole={whole} />}
      {shown.channels.length > channels.length && (
        <div class="cap-more"><button class="btn" type="button" onClick={() => setEvery(true)}>Show all {shown.channels.length} channels</button></div>
      )}
      <Channels shown={shown} open={!ask} show={ask && jump} />
    </>
  );
}

const still = () => {};

function Asked({ bench, piece }: { bench: number; piece: BenchPiece }) {
  const box = useRef<HTMLElement>(null);
  const { seen } = useSeen(box);
  const covered = useContext(Covered);
  const [shown, setShown] = useState<CaptureShown | null>(null);
  const [trouble, setTrouble] = useState<Trouble | null>(null);
  const [waiting, setWaiting] = useState(true);
  const width = useRef(0);
  const last = useRef<Span | null>(null);
  const asking = useRef<Asker | null>(null);
  const reading = seen && !covered;
  const want = (view: Span | null, now = false) => {
    last.current = view;
    setWaiting(true);
    asking.current?.want(view, now);
  };
  useEffect(() => {
    if (!reading) return;
    const asks = asker((view, abort) => getCapture(bench, piece.id, view, Math.min(MOST, width.current || box.current!.clientWidth), abort), (got, more) => {
      const wrong = got === 'failed' ? 'away' : got === null ? 'removed' : drawable(got) ? null : (got.state as Trouble);
      if (got !== 'failed' && got !== null && !wrong) setShown(got);
      setTrouble(wrong);
      setWaiting(more);
    });
    asking.current = asks;
    want(last.current, true);
    return () => { asks.stop(); asking.current = null; };
  }, [reading]);
  return (
    <figure class="chart capture" ref={box} data-state={trouble ?? shown?.state ?? 'loading'}>
      {!shown && !trouble && <p class="cap-wait meta">Reading the capture…</p>}
      {trouble && (
        <p class="cap-trouble" role="alert">
          <span>{TROUBLE[trouble].said}{shown && ' This is the last stretch that was read.'}</span>
          {TROUBLE[trouble].again && <button class="btn" type="button" onClick={() => want(last.current, true)}>Try again</button>}
        </p>
      )}
      {shown && <><Summary shown={shown} /><Drawn shown={shown} waiting={waiting} ask={want} sized={(w) => { width.current = w; }} /></>}
    </figure>
  );
}

export function CaptureView({ bench, piece }: { bench: number; piece: BenchPiece }) {
  const given = useContext(Captured)?.[piece.id];
  const photographed = useContext(Photographed);
  if (!piece.body.trim()) return <div class="pbody"><span class="meta">Empty. Edit to name the file it shows.</span></div>;
  if (!photographed) return <Asked key={piece.body} bench={bench} piece={piece} />;
  if (!given) return <div class="pbody"><span class="unk">a capture this look was not given</span></div>;
  if (!drawable(given)) return <figure class="chart capture"><p class="cap-trouble">{TROUBLE[given.state as Trouble].said}</p></figure>;
  return <figure class="chart capture"><Summary shown={given} /><Drawn shown={given} waiting={false} ask={null} sized={still} /></figure>;
}
