// A result's place among its versions, read from the bench's pieces (`version_number`, `version_of`): the chip it wears,
// the newer one an older version points to, the save it falls under, and what a person's edit needs of the chat: which text-like pieces take one,
// and the turn to put the new version under. An old version never changes; a newer one is a piece of its own.
import { computed } from '@preact/signals';
import type { BenchPiece, PieceKind } from '../../api/types';
import { reduced } from '../../shell/motion';
import { typedOn } from '../her/unsent';
import { piecesById, summary, talks } from './openChat';

/** For each piece, the newest piece made from it (the highest version, then the latest made). */
export const newerOf = computed<ReadonlyMap<number, BenchPiece>>(() => {
  const out = new Map<number, BenchPiece>();
  for (const p of piecesById.value.values()) {
    if (p.version_of === null) continue;
    const had = out.get(p.version_of);
    if (!had || p.version_number > had.version_number || (p.version_number === had.version_number && p.id > had.id)) out.set(p.version_of, p);
  }
  return out;
});

/** The version this one was made from, when the bench still holds it. */
export function olderOf(piece: BenchPiece): BenchPiece | undefined {
  return piece.version_of === null ? undefined : piecesById.value.get(piece.version_of);
}

/** The saved piece `piece` reads as saved through: itself, else the nearest one it is a later version of; null when none is.
 * A save covers the piece saved and its later versions, not earlier ones. */
export function savedAs(piece: BenchPiece, saved: ReadonlySet<number>): number | null {
  const seen = new Set<number>();
  for (let p: BenchPiece | undefined = piece; p && !seen.has(p.id); p = olderOf(p)) {
    if (saved.has(p.id)) return p.id;
    seen.add(p.id);
  }
  return null;
}

/** Whether a person's edit can make a new version of a piece of this kind: its body is text they type (an automation's
 * is its config's JSON), not a page, a job's card or bytes. */
export function takesEdit(kind: PieceKind | undefined): boolean {
  return kind?.family === 'stored' && (kind.format === 'markdown' || kind.format === 'plain' || kind.format === 'code' || kind.format === 'automation');
}

/** The person's newest turn the chat has stored, which a version they make is drawn under; null when it has none. */
export function ownTurn(): number | null {
  for (const t of [...talks.value].reverse()) {
    for (const l of [...t.lines].reverse()) if (l.author === 'person' && l.turn !== undefined) return l.turn;
  }
  return null;
}

/** Brings piece `id` into view under its turn and puts focus on it; false when this page does not draw it. */
export function showPiece(id: number): boolean {
  const el = document.getElementById(`piece-${id}`);
  if (!el) return false;
  el.scrollIntoView({ block: 'center', behavior: reduced() ? 'auto' : 'smooth' });
  el.focus({ preventScroll: true });
  return true;
}

/** Puts "Continue from v2 of “Title”: " in the chat's composer and focuses it after those words, to be finished and sent as a
 * message like any other. */
export function continueFrom(piece: BenchPiece): void {
  const words = `Continue from v${piece.version_number} of \u201c${piece.title}\u201d: `;
  typedOn(`chat:${summary.value?.id ?? 0}`, words);
  requestAnimationFrame(() => {
    const box = document.querySelector<HTMLTextAreaElement>('.chat-foot textarea');
    box?.focus();
    box?.setSelectionRange(words.length, words.length);
  });
}
