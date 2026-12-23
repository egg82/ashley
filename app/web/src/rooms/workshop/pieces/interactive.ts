// What an interactive piece's card decides without a screen: whether its page may start, and the look it is handed.
import type { BenchPiece } from '../../../api/types';

/** The sealed document a page runs in (`src/frame/`). */
export const FRAME = '/interactive-frame.html';

/** One version of one piece, as a person's Start is remembered: a changed page is asked about again. */
export const startKey = (bench: number, piece: Pick<BenchPiece, 'id' | 'piece_version'>) => `${bench}:${piece.id}:${piece.piece_version}`;

/** Whether the page waits for a person: it is marked as written from outside words and nobody has started this version. */
export const waits = (bench: number, piece: Pick<BenchPiece, 'id' | 'piece_version' | 'outside'>, started: ReadonlySet<string>) =>
  piece.outside && !started.has(startKey(bench, piece));

/** The CSS variables her page is handed, and the token of this look each one takes. */
const VARS = { '--ink': '--ink', '--muted': '--muted', '--paper': '--card', '--raised': '--hover', '--rule': '--edge', '--accent': '--blue', '--font': '--f-body' };

export function lookOf(token: (name: string) => string): { scheme: string; vars: Record<string, string> } {
  return { scheme: token('color-scheme').trim(), vars: Object.fromEntries(Object.entries(VARS).map(([name, from]) => [name, token(from).trim()])) };
}
