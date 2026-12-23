// An interactive piece: her page, run in the sealed frame (`src/frame/interactive-frame.html`) only while the card is on
// screen on a visible page and not under its own large view, so nothing keeps running unseen; the page keeps no state.
// A page marked as written from outside words starts when a person says so, and never in a look. Esc inside the page
// gives the keyboard back to the card. In a look the drawing registers with `tracked`, so the picture waits for it.
import { signal } from '@preact/signals';
import { useContext, useEffect, useRef, useState } from 'preact/hooks';
import type { BenchPiece } from '../../../api/types';
import { tracked } from '../solid/drawing';
import { FRAME, lookOf, startKey, waits } from './interactive';
import { useOnScreen } from './onScreen';
import { Covered, Photographed } from './plan';
import { Status } from './Status';

/** The versions a person has started, for as long as this page is open. */
const started = signal<ReadonlySet<string>>(new Set());

/** How long a look waits for a page that never says it is shown, and how long after it says so it gets to draw. */
const GIVE_UP_MS = 5000;
const SETTLE_MS = 300;

function Page({ body, title, leave }: { body: string; title: string; leave: () => void }) {
  const frame = useRef<HTMLIFrameElement>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    const el = frame.current!;
    let drawn = () => {};
    void tracked(new Promise<void>((done) => { drawn = done; setTimeout(done, GIVE_UP_MS); }));
    const heard = (e: MessageEvent) => {
      if (e.source !== el.contentWindow) return;
      const said = (e.data as { ashley?: string; message?: string } | null) ?? {};
      if (said.ashley === 'ready') {
        const style = getComputedStyle(document.documentElement);
        el.contentWindow!.postMessage({ ashley: 'page', html: body, ...lookOf((name) => style.getPropertyValue(name)) }, '*');
      }
      if (said.ashley === 'shown') setTimeout(drawn, SETTLE_MS);
      if (said.ashley === 'error') setError(String(said.message));
      if (said.ashley === 'leave') leave();
    };
    window.addEventListener('message', heard);
    el.src = FRAME;
    return () => { window.removeEventListener('message', heard); drawn(); };
  }, [body]);
  return (
    <>
      <iframe ref={frame} sandbox="allow-scripts" referrerpolicy="no-referrer" title={title} />
      {error !== null && (
        <div class="interactive-broke" role="alert">
          <Status tone="bad" word="A script on this page stopped with an error">{error}</Status>
        </div>
      )}
    </>
  );
}

export function InteractiveView({ bench, piece }: { bench: number; piece: BenchPiece }) {
  const box = useRef<HTMLDivElement>(null);
  const onScreen = useOnScreen(box);
  const covered = useContext(Covered);
  const photographed = useContext(Photographed);
  const waiting = waits(bench, piece, started.value);
  const runs = !waiting && (photographed || (onScreen && !covered));
  const start = () => { started.value = new Set(started.value).add(startKey(bench, piece)); };
  return (
    <div class="pbody bleed interactive" ref={box} tabIndex={-1}>
      {waiting && (
        <div class="interactive-wait">
          <p>Not started. This page was written after she read something from outside your household, so it waits for you.</p>
          <button class="btn sm" type="button" onClick={start}>Start page</button>
        </div>
      )}
      {runs && <Page key={startKey(bench, piece)} body={piece.body} title={piece.title} leave={() => box.current?.focus()} />}
    </div>
  );
}
