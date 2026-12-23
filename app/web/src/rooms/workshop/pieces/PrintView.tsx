// A print on a project (`model/print.ts`): which printer, how far along and how long is left as the printer card says them
// (`components/parts/Printer.tsx`), then how it ended. Read only while the card is on screen, the page visible and the
// card not under its own large view; a print that ended is not asked for again while the card stays. No control. A look
// draws no print.
import { useContext, useEffect, useRef, useState } from 'preact/hooks';
import { piecePrint, type PrintShown } from '../../../api/prints';
import type { BenchPiece } from '../../../api/types';
import { progressOf, SAID as PRINTER_SAID } from '../../../components/parts/Printer';
import { printerView } from '../../../components/parts/printerView';
import { hour, locale } from '../../../household/format';
import { watchPrint } from '../model/print';
import { useOnScreen, wait } from './onScreen';
import { Covered, Photographed } from './plan';

const SAID: Record<PrintShown['state'], string> = {
  queued: 'Waiting in the queue', printing: 'Printing', finished: 'Finished', failed: 'Failed', cancelled: 'Cancelled',
  skipped: 'Skipped', not_found: 'Not found', unreachable: 'Not answering', refused: 'Not allowed',
};

const NOTE: Partial<Record<PrintShown['state'], string>> = {
  not_found: "This print isn't in the print queue any more.",
  unreachable: "Can't read the print service right now. Trying again.",
  refused: "The print service turned the household's key away.",
};

const ended = (iso: string) =>
  new Date(iso).toLocaleString(locale(), { month: 'short', day: 'numeric', hour: hour(), minute: '2-digit' });

export function PrintCard({ shown }: { shown: PrintShown }) {
  const { state, printer } = shown;
  const view = printer && printerView([printer], printer.printer_id);
  const said = view ? (view.status === 'other' ? view.word ?? '' : PRINTER_SAID[view.status]) : SAID[state];
  const at = view?.status ?? (state === 'failed' ? 'failed' : 'other');
  const where = shown.printer_name ?? (state === 'queued' ? 'No printer yet' : 'Print');
  const note = state === 'printing' && !view ? "The printer isn't saying how far along this print is." : NOTE[state];
  return (
    <div class={`k-printer ${at}`}>
      <div class="k-printer-top">
        <h3 class="label">{where}</h3>
        <span class="k-printer-state">{said}</span>
      </div>
      {shown.print_name && <p class="k-printer-job">{shown.print_name}</p>}
      {view && view.status !== 'offline' && progressOf(view)}
      {shown.ended_at && <p class="meta k-printer-meta">{ended(shown.ended_at)}</p>}
      {note && <p class="meta k-printer-meta">{note}</p>}
    </div>
  );
}

function Print({ bench, piece }: { bench: number; piece: BenchPiece }) {
  const box = useRef<HTMLDivElement>(null);
  const onScreen = useOnScreen(box);
  const on = !useContext(Covered) && onScreen;
  const [shown, setShown] = useState<PrintShown | null>(null);
  /** The body whose print has ended, as last read. */
  const settled = useRef<string | null>(null);
  useEffect(() => {
    if (!on || settled.current === piece.body) return;
    const stop = new AbortController();
    void watchPrint((signal) => piecePrint(bench, piece.id, signal), (got) => {
      settled.current = got.again_ms === 0 ? piece.body : null;
      setShown(got);
    }, wait, stop.signal);
    return () => stop.abort();
  }, [on, piece.id, piece.body]);
  return (
    <div class="pbody print" ref={box} data-state={shown?.state ?? 'loading'}>
      {shown ? <PrintCard shown={shown} /> : <span class="meta">Reading the print…</span>}
    </div>
  );
}

export function PrintView({ bench, piece }: { bench: number; piece: BenchPiece }) {
  if (useContext(Photographed)) return <div class="pbody"><span class="meta">A live print, which a look does not draw.</span></div>;
  return <Print bench={bench} piece={piece} />;
}
