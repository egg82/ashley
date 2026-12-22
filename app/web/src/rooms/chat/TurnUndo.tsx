// "Undo this turn", under an answer of hers whose turn changed the chat's bench (`undoTurn.ts`).
import type { Line } from '../her/overlay';
import { bench, refresh } from './openChat';
import { takeBackTurn, takingBack } from './pieceActs';
import { turnUndoOf } from './undoTurn';

export function TurnUndo({ lines, line, ids }: { lines: readonly Line[]; line: Line; ids: readonly number[] | undefined }) {
  const at = bench.value;
  if (!at || at.bench.closed_at !== null) return null;
  const turn = turnUndoOf(lines, line, ids ?? [], at.recent);
  if (!turn) return null;
  return (
    <p class="chat-turn-undo">
      {turn.done
        ? <span class="meta">Already undone</span>
        : <button class="linkish" type="button" disabled={takingBack.value} onClick={() => void takeBackTurn(at.bench.id, turn.seq, refresh)}>Undo this turn</button>}
    </p>
  );
}
