// What a chat's bench view puts on show: its results in the order its turns made them (newest last), the one on the stage,
// and her last line as the caption. A piece the bench no longer holds is left out, as the chat page leaves it out.
import { signal } from '@preact/signals';
import type { BenchPiece } from '../../api/types';
import type { Line } from '../her/overlay';
import type { Talk } from './openChat';

/** The ids of the pieces the turns made, oldest first, each once. */
export function resultIds(talks: readonly Talk[]): number[] {
  const seen = new Set<number>();
  for (const t of talks) for (const ids of t.pieces.values()) for (const id of ids) seen.add(id);
  return [...seen];
}

/** The results the bench still holds, oldest first. */
export function resultsOf(talks: readonly Talk[], byId: ReadonlyMap<number, BenchPiece>): BenchPiece[] {
  return resultIds(talks).flatMap((id) => byId.get(id) ?? []);
}

/** Her last line, the one captioned; null while she has said nothing here. */
export function captionOf(talks: readonly Talk[]): Line | null {
  for (let i = talks.length - 1; i >= 0; i--) {
    const lines = talks[i]!.lines;
    for (let j = lines.length - 1; j >= 0; j--) if (lines[j]!.author === 'ashley' && lines[j]!.text.trim()) return lines[j]!;
  }
  return null;
}

/** The newest result: of the newest turn that made any, the one `takesStage` says is for the stage (a 3D model), else its last. */
export function newest(talks: readonly Talk[], byId: ReadonlyMap<number, BenchPiece>, takesStage: (p: BenchPiece) => boolean): BenchPiece | null {
  let found: BenchPiece[] = [];
  for (const t of talks) for (const ids of t.pieces.values()) {
    const held = ids.flatMap((id) => byId.get(id) ?? []);
    if (held.length) found = held;
  }
  return found.filter(takesStage).at(-1) ?? found.at(-1) ?? null;
}

/** The piece the person switched the stage to; null means the newest. */
export const chosen = signal<number | null>(null);

/** The piece on the stage: the one chosen if it is still a result, else the newest. */
export function staged(results: readonly BenchPiece[], pick: number | null, lead: BenchPiece | null): BenchPiece | null {
  return results.find((p) => p.id === pick) ?? lead ?? results.at(-1) ?? null;
}
