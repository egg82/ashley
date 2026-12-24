// What a chat's bench view puts on show: its results in the order its turns made them (newest last), the one on the stage,
// what versions it says it is, and the
// caption: the last line of each of them, and the answers hers offers. A result the bench no longer holds is left out, as
// the chat page leaves it out.
import { signal } from '@preact/signals';
import type { BenchPiece } from '../../api/types';
import { choicesOn } from '../her/choicesView.ts';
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

function lastLine(talks: readonly Talk[], author: Line['author']): Line | null {
  for (let i = talks.length - 1; i >= 0; i--) {
    const lines = talks[i]!.lines;
    for (let j = lines.length - 1; j >= 0; j--) if (lines[j]!.author === author && lines[j]!.text.trim()) return lines[j]!;
  }
  return null;
}

export interface Caption {
  /** The person's last line, one still on its way or left without a reply too; null before they have said anything. */
  yours: Line | null;
  /** Her last line; null while she has said nothing here. */
  hers: Line | null;
  /** Whether `hers` is from before the person agreed to something (`Line.agreed`) and nothing on it still waits
   * (`Line.agree`). */
  past: boolean;
  /** The answers `hers` offers, when the chat would draw them under it (`choicesOn`, on the newest conversation). */
  choices: readonly string[];
}

export function captionOf(talks: readonly Talk[], thinking: boolean): Caption {
  const hers = lastLine(talks, 'ashley');
  const newestLines = talks.at(-1)?.lines ?? [];
  const at = hers ? newestLines.indexOf(hers) : -1;
  const lines = talks.flatMap((t) => t.lines);
  return {
    yours: lastLine(talks, 'person'),
    hers,
    past: hers !== null && hers.agree === undefined && lines.slice(lines.indexOf(hers) + 1).some((l) => l.agreed),
    choices: at < 0 ? [] : choicesOn(newestLines[at]!, at < newestLines.length - 1, thinking),
  };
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

/** The piece on the stage: the one chosen while the bench holds it, one of the results or not, else the newest. */
export function staged(byId: ReadonlyMap<number, BenchPiece>, results: readonly BenchPiece[], pick: number | null, lead: BenchPiece | null): BenchPiece | null {
  return (pick === null ? undefined : byId.get(pick)) ?? lead ?? results.at(-1) ?? null;
}

/** What `chosen` becomes to put piece `id` on the stage: the newest result is left unpicked, so the stage goes on following it. */
export function pickOf(id: number, lead: BenchPiece | null): number | null {
  return id === lead?.id ? null : id;
}

/** What `chosen` becomes when she moves the stage of chat `here`'s view: `current` for another chat's. Her null is the
 * newest result, followed again. */
export function herPick(here: number, chat: number, piece: number | null, lead: BenchPiece | null, current: number | null): number | null {
  if (chat !== here) return current;
  return piece === null ? null : pickOf(piece, lead);
}

/** The version a piece says it is, "v2, from v1"; null for a piece with no other version. */
export function versionSays(piece: BenchPiece, older: BenchPiece | undefined, newer: BenchPiece | undefined): string | null {
  if (piece.version_number <= 1 && !newer) return null;
  return older ? `v${piece.version_number}, from v${older.version_number}` : `v${piece.version_number}`;
}

/** The version a chip adds to its title, when another chip has the same one. */
export function chipVersion(piece: BenchPiece, all: readonly BenchPiece[]): string | null {
  return all.some((p) => p.id !== piece.id && p.title === piece.title) ? `v${piece.version_number}` : null;
}
