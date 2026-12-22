// Which answer of hers takes "Undo this turn", read from the bench's log (`by_turn`, `author`, `undone_by`), and what a
// refusal says. Pure.
import type { LoggedCommand, TurnRefused } from '../../api/types';
import type { Line } from '../her/overlay';
import { whyNot } from '../workshop/pieces/why.ts';

/** The commands no Undo names (`postgres_turn.NOT_UNDONE`). */
export const NOT_UNDONE: ReadonlySet<LoggedCommand['type']> = new Set(['undo', 'run', 'propose', 'install', 'cue', 'point', 'surfaced']);

export interface TurnUndo {
  /** A command of the turn, which `undo-turn` takes. */
  seq: number;
  /** Every change of the turn has been undone. */
  done: boolean;
}

/** The turn `answer` answered, when the log shows it changed the bench: of the messages since her last answer, the only one
 *  with changes of hers, all of them to pieces under `answer`. Null when the log no longer carries it or it is not certain
 *  which message it was. */
export function turnUndoOf(lines: readonly Line[], answer: Line, pieceIds: readonly number[], recent: readonly LoggedCommand[]): TurnUndo | null {
  if (answer.author !== 'ashley' || answer.follows) return null;
  const asked = new Set<number>();
  for (let i = lines.indexOf(answer) - 1; i >= 0; i--) {
    const line = lines[i]!;
    if (line.author === 'ashley') {
      if (!line.follows) break;
    } else if (line.turn !== undefined) asked.add(line.turn);
  }
  const rows = recent.filter((c) => c.outcome === 'accepted' && c.author === 'ashley' && !NOT_UNDONE.has(c.type) && c.by_turn !== null && asked.has(c.by_turn));
  const first = rows[0];
  if (!first || rows.some((c) => c.by_turn !== first.by_turn)) return null;
  const pieces = rows.flatMap((c) => c.piece_id ?? []);
  // A rename names no piece, so only a lone message can be told to be the one that made it.
  if (pieces.length ? pieces.some((p) => !pieceIds.includes(p)) : asked.size > 1) return null;
  return { seq: first.seq, done: rows.every((c) => c.undone_by !== null) };
}

/** A 409's message: nothing was undone, and each reason once. */
export function refusedSays(reply: TurnRefused): string {
  return `Nothing was undone. ${[...new Set(reply.refused.map((r) => whyNot(r.reason)))].join(' ')}`;
}
