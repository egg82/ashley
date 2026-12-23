// What an interactive piece's card decides without a screen: whether its page may start, and the look it is handed.
import type { BenchPiece } from '../../../api/types';

/** The sealed document a page runs in (`src/frame/`). */
export const FRAME = '/interactive-frame.html';

/** One version of one piece, as a person's Start is remembered: a changed page is asked about again. */
export const startKey = (bench: number, piece: Pick<BenchPiece, 'id' | 'piece_version'>) => `${bench}:${piece.id}:${piece.piece_version}`;

/** Why the page waits for a person, or null when it may start by itself: it is marked as written from outside words, or
 * it is in `stalled`, and nobody has started this version. */
export const waits = (
  bench: number, piece: Pick<BenchPiece, 'id' | 'piece_version' | 'outside'>, started: ReadonlySet<string>, stalled: ReadonlySet<string>,
): 'outside' | 'stalled' | null => {
  const key = startKey(bench, piece);
  if (started.has(key)) return null;
  return piece.outside ? 'outside' : stalled.has(key) ? 'stalled' : null;
};

const STARTING = 'ashley.starting.';

/** The versions that never got through their start in this browser: a loop in her script can freeze the whole tab, which
 * would freeze it again each time the chat opened. Read once, as the client loads. */
export function stalledIn(storage: () => Storage): ReadonlySet<string> {
  try {
    return new Set(Object.keys(storage()).filter((k) => k.startsWith(STARTING)).map((k) => k.slice(STARTING.length)));
  } catch {
    return new Set();
  }
}

/** Writes down that version `key` is starting; the call it returns strikes it off, which a frozen tab never makes. */
export function starting(storage: () => Storage, key: string): () => void {
  try {
    storage().setItem(STARTING + key, '1');
    return () => storage().removeItem(STARTING + key);
  } catch {
    return () => undefined;
  }
}

/** The CSS variables her page is handed, and the token of this look each one takes. */
const VARS = { '--ink': '--ink', '--muted': '--muted', '--paper': '--card', '--raised': '--hover', '--rule': '--edge', '--accent': '--blue', '--font': '--f-body' };

export function lookOf(token: (name: string) => string): { scheme: string; vars: Record<string, string> } {
  return { scheme: token('color-scheme').trim(), vars: Object.fromEntries(Object.entries(VARS).map(([name, from]) => [name, token(from).trim()])) };
}
