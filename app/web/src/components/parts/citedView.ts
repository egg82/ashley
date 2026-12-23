// What the card of a cited conversation turn, bench or piece says, read from its record when the card is drawn: pure, so
// that gone and unread are told apart without a screen.
import type { BenchDetail, PastConversation } from '../../api/types';
import { day, destinationOf, saidBy } from './findView.ts';
import type { CitedSource, Destination } from './sources.ts';

export type CitedKind = 'turn' | 'bench';

export type CitedPlace = Extract<Destination, { to: 'conversation' | 'bench' }>;

/** Where the record `ref` names lives, by Find's own rule; null for a ref that names no place. */
export function citedPlace(kind: CitedKind, ref: string): CitedPlace | null {
  const [outer, inner] = ref.split('/');
  const to = destinationOf(kind === 'turn' ? { kind: 'conversation', ref: inner ?? '', within: outer ?? null } : { kind: 'workshop', ref, within: null });
  return to.to === 'conversation' || to.to === 'bench' ? to : null;
}

/** What the place is called in a line about it: a bench is a project to the person, and a piece on it a result. */
export function nounOf(place: CitedPlace): 'conversation' | 'project' | 'result' {
  if (place.to === 'conversation') return 'conversation';
  return place.piece === null ? 'project' : 'result';
}

export interface CitedRecord {
  what: string;
  /** The words said, or the bench's or piece's title. */
  words: string;
  /** Who said the words, or the bench a piece is on. */
  from: string | null;
  day: string | null;
}

/** `gone`: erased, or not this person's to read. `failed`: nothing is known either way. */
export type CitedRead = CitedRecord | 'gone' | 'failed';

function turnOf(past: PastConversation, id: number, now: Date): CitedRead {
  const turn = past.lines.find((t) => t.id === id);
  return turn ? { what: 'From a conversation', words: turn.text, from: saidBy(turn), day: day(turn.at, null, now) } : 'gone';
}

function benchOf(detail: BenchDetail, id: number | null, now: Date): CitedRead {
  const { bench } = detail;
  if (id === null) return { what: 'A project', words: bench.title, from: null, day: day(bench.opened_at, null, now) };
  const piece = [...detail.pieces, ...detail.shelf].find((p) => p.id === id);
  return piece ? { what: 'A result', words: piece.title, from: bench.title, day: day(piece.changed_at, null, now) } : 'gone';
}

export async function readCited(source: CitedSource, place: CitedPlace, now = new Date()): Promise<CitedRead> {
  try {
    return place.to === 'conversation'
      ? turnOf(await source.conversation(place.conversation), place.turn, now)
      : benchOf(await source.bench(place.bench), place.piece, now);
  } catch (error) {
    return (error as { status?: number }).status === 404 ? 'gone' : 'failed';
  }
}
