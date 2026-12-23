// A result shown large, over a chat's or a project's page: focus moves into it, Esc or Close puts the page back as it was (the page
// beneath is only covered, so it keeps its scroll) and focus returns to the button that opened it.
import { signal } from '@preact/signals';
import type { ComponentChildren } from 'preact';
import { useEffect, useRef } from 'preact/hooks';
import type { BenchPiece } from '../../api/types';
import { rules } from '../workshop/model/benches';
import { KindIcon } from '../workshop/pieces/KindIcon';
import { PieceBody } from '../workshop/pieces/renderers';
import { bench, benchClosed, piecesById, refresh } from './openChat';
import { ResultControls } from './ResultControls';
import { VersionChips } from './VersionChips';
import { showPiece } from './versions';

const at = signal<{ id: number; from: Element | null } | null>(null);

/** Shows piece `id` large; the focused button is where focus returns. */
export function openLarge(id: number): void {
  at.value = { id, from: document.activeElement };
}

/** Goes to piece `id` from a body that names it: under its turn when the chat draws it there, else large. */
export function jumpTo(id: number): void {
  if (at.value) at.value = { id, from: at.value.from };
  else if (!showPiece(id)) openLarge(id);
}

/** Puts the chat back: nothing is large. */
export function closeLarge(): void {
  at.value = null;
}

/** Whether piece `id` is the one shown large. */
export function isLarge(id: number): boolean {
  return at.value?.id === id;
}

const TABBABLE = 'button, a[href], input, textarea, select, iframe, [tabindex]:not([tabindex="-1"])';

/** Tab stays among the overlay's own controls. */
function keep(e: KeyboardEvent, box: HTMLElement | null, close: () => void): void {
  if (e.key === 'Escape') {
    e.preventDefault();
    close();
    return;
  }
  if (e.key !== 'Tab' || !box) return;
  const all = Array.from(box.querySelectorAll<HTMLElement>(TABBABLE)).filter((el) => !el.hasAttribute('disabled'));
  const first = all[0];
  const last = all.at(-1);
  if (!first || !last) return;
  if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
  if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
}

interface View {
  piece: BenchPiece;
  bench: number;
  closed: boolean;
  reread: () => Promise<void>;
  /** Where focus returns when it closes. */
  from: Element | null;
  close: () => void;
  /** What stands between the title and Close. */
  tools: ComponentChildren;
}

/** `piece` over whatever page draws this, with what can be done to it. */
export function LargeView({ piece, bench: at, closed, reread, from, close, tools }: View) {
  const box = useRef<HTMLDivElement>(null);
  const shut = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    shut.current?.focus({ preventScroll: true });
    return () => (from as HTMLElement | null)?.focus?.({ preventScroll: true });
  }, [from]);
  const kind = rules.value?.kinds.find((k) => k.name === piece.kind);
  return (
    <div class="chat-large" role="dialog" aria-modal="true" aria-label={`${piece.title}, large`} ref={box} onKeyDown={(e) => keep(e, box.current, close)}>
      <header class="chat-large-head">
        <span class="chat-piece-glyph" aria-hidden="true"><KindIcon kind={kind} /></span>
        <b>{piece.title}</b>
        {tools}
        <button class="btn sm" type="button" ref={shut} onClick={close}>Close</button>
      </header>
      <div class="chat-large-body">
        <PieceBody bench={at} piece={piece} kind={kind} closed={closed} reread={reread} />
        <ResultControls key={piece.id} bench={at} piece={piece} kind={kind} closed={closed} reread={reread} />
      </div>
    </div>
  );
}

/** The chat's result opened by `openLarge`. */
export function Large() {
  const open = at.value;
  const piece = open ? piecesById.value.get(open.id) : undefined;
  const room = bench.value?.bench.id;
  if (!open || !piece || room === undefined) return null;
  return <LargeView piece={piece} bench={room} closed={benchClosed.value} reread={refresh} from={open.from} close={closeLarge} tools={<VersionChips piece={piece} />} />;
}
