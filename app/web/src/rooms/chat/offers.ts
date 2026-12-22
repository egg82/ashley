// The pure parts of a result's options: what its menu offers, what she said about it, and the Undo of a change just made.
import type { BenchDetail, BenchPiece, CommandApplied, CommandRefused, CommandRequest } from '../../api/types';
import type { Talk } from './openChat';

export interface Offers {
  edit: boolean;
  archive: boolean;
  restore: boolean;
  remove: boolean;
  /** The `order` Move earlier sends; null when the piece is first or not on the layout. */
  earlier: number | null;
  /** The other pieces on the layout, which Link to… offers. */
  targets: readonly BenchPiece[];
  /** The bench's links with this piece at either end, each of which can be taken away. */
  links: BenchDetail['links'];
  download: { url: string; name: string } | null;
}

/** What the menu of `piece` offers; `typed` is whether its kind's text can be edited into a new version. An archived piece
 * (on the shelf) takes Restore and no other change, and a closed bench takes none. */
export function offersFor(piece: BenchPiece, bench: BenchDetail, typed: boolean): Offers {
  const open = bench.bench.closed_at === null;
  const layout = [...bench.pieces].sort((a, b) => a.placement.order - b.placement.order);
  const at = layout.findIndex((p) => p.id === piece.id);
  const on = open && at >= 0;
  const file = piece.file;
  return {
    edit: on && typed,
    archive: on,
    restore: open && bench.shelf.some((p) => p.id === piece.id),
    remove: on,
    earlier: on && at > 0 ? at - 1 : null,
    targets: on ? layout.filter((p) => p.id !== piece.id) : [],
    links: on ? bench.links.filter((l) => l.from_id === piece.id || l.to_id === piece.id) : [],
    download: file?.url ? { url: file.url, name: file.name } : null,
  };
}

/** The Undo of `command` as the bench answered it: it names the reply's `seq`. A refusal changed nothing, and an Undo has
 * none of its own, so both answer null. */
export function undoOf(command: CommandRequest, reply: CommandApplied | CommandRefused): CommandRequest | null {
  return 'reason' in reply || command.type === 'undo' ? null : { type: 'undo', seq: reply.seq };
}

/** Her lines over the turns that made any version of `piece`, oldest first, among the conversations read so far. */
export function linesAbout(piece: BenchPiece, pieces: ReadonlyMap<number, BenchPiece>, talks: readonly Talk[]): { piece: BenchPiece; text: string }[] {
  const root = (p: BenchPiece): number => {
    const older = p.version_of === null ? undefined : pieces.get(p.version_of);
    return older ? root(older) : p.id;
  };
  const mine = root(piece);
  return talks.flatMap((talk) => talk.lines.flatMap((line) => {
    if (line.author !== 'ashley' || line.turn === undefined) return [];
    return (talk.pieces.get(line.turn) ?? []).flatMap((id) => {
      const made = pieces.get(id);
      return made && root(made) === mine ? [{ piece: made, text: line.text }] : [];
    });
  }));
}
