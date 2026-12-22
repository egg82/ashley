// A result shown large, over the chat's main area: focus moves into it, Esc or Close puts the chat back as it was (the page
// beneath is only covered, so it keeps its scroll) and focus returns to the button that opened it.
import { signal } from '@preact/signals';
import { useEffect, useRef } from 'preact/hooks';
import { rules } from '../workshop/model/benches';
import { glyphOf, PieceBody } from '../workshop/pieces/renderers';
import { bench, piecesById } from './openChat';
import { ResultControls } from './ResultControls';
import { VersionChips } from './VersionChips';

const at = signal<{ id: number; from: Element | null } | null>(null);

/** Shows piece `id` large; the focused button is where focus returns. */
export function openLarge(id: number): void {
  at.value = { id, from: document.activeElement };
}

/** Puts the chat back: nothing is large. */
export function closeLarge(): void {
  at.value = null;
}

const TABBABLE = 'button, a[href], input, textarea, select, [tabindex]:not([tabindex="-1"])';

/** Tab stays among the overlay's own controls. */
function keep(e: KeyboardEvent, box: HTMLElement | null): void {
  if (e.key === 'Escape') {
    e.preventDefault();
    closeLarge();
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

export function Large() {
  const open = at.value;
  const piece = open ? piecesById.value.get(open.id) : undefined;
  const box = useRef<HTMLDivElement>(null);
  const close = useRef<HTMLButtonElement>(null);
  const shown = piece !== undefined;
  useEffect(() => {
    if (!shown || !open) return;
    close.current?.focus({ preventScroll: true });
    return () => (open.from as HTMLElement | null)?.focus?.({ preventScroll: true });
  }, [shown, open]);
  const room = bench.value?.bench.id;
  if (!piece || room === undefined) return null;
  const kind = rules.value?.kinds.find((k) => k.name === piece.kind);
  return (
    <div class="chat-large" role="dialog" aria-modal="true" aria-label={`${piece.title}, large`} ref={box} onKeyDown={(e) => keep(e, box.current)}>
      <header class="chat-large-head">
        <span class="chat-piece-glyph" aria-hidden="true">{glyphOf(kind)}</span>
        <b>{piece.title}</b>
        <VersionChips piece={piece} />
        <button class="btn sm" type="button" ref={close} onClick={closeLarge}>Close</button>
      </header>
      <div class="chat-large-body">
        <PieceBody bench={room} piece={piece} kind={kind} />
        <ResultControls key={piece.id} bench={room} piece={piece} kind={kind} />
      </div>
    </div>
  );
}
