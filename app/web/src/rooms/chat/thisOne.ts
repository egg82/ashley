// What "this one" is in a chat's bench view: a part of the model on the stage, marked either by the person's tap on its
// marker or by her pointing at it (`BenchPiece.part_pointer`). The newer of the two holds. The person's tap goes with
// their next messages as `pointing` and `part` (`openChat.send`); hers is read back from the bench. On a code piece it is
// the lines she highlighted (`BenchPiece.line_pointer`); on an image, the region she outlined (`region_pointer`).
import { signal } from '@preact/signals';
import type { BenchPiece, ReportPart } from '../../api/types';
import { lineWords } from '../workshop/model/lines.ts';

/** The person's tap: the part `part` of piece `piece`, made while her pointer on it was command `over` (null: none). */
export interface Tapped {
  piece: number;
  part: string;
  over: number | null;
}

/** "This one" as the screen shows it: whose mark it is and which part, which lines, or that it is part of the picture. */
export interface Marked {
  part: string;
  by: 'person' | 'ashley';
}

export const tapped = signal<Tapped | null>(null);

/** The parts of the piece's latest run, in the report's order; empty when its run left no report. */
export function partsOf(piece: BenchPiece): ReportPart[] {
  return piece.last_run?.run_output?.report?.parts ?? [];
}

/** "This one" on `piece`: the person's tap, unless she has pointed since; her pointer otherwise. A mark naming a part
 * the latest run no longer reports is no mark. */
export function markedOn(piece: BenchPiece, tap: Tapped | null): Marked | null {
  if (piece.line_pointer) return { part: lineWords(piece.line_pointer), by: 'ashley' };
  if (piece.region_pointer) return { part: 'the marked part of the picture', by: 'ashley' };
  const names = new Set(partsOf(piece).map((p) => p.name));
  const hers = piece.part_pointer;
  const mine = tap && tap.piece === piece.id ? tap : null;
  const found: Marked | null = mine && (hers === null || hers.seq === mine.over)
    ? { part: mine.part, by: 'person' }
    : hers ? { part: hers.part, by: 'ashley' } : null;
  return found && names.has(found.part) ? found : null;
}

/** The person's tap on `part` of `piece`, over her pointer as it is now. */
export function tapOn(piece: BenchPiece, part: string): Tapped {
  return { piece: piece.id, part, over: piece.part_pointer?.seq ?? null };
}

/** What a message sent now says the person is pointing at: their tap, while it is still "this one" on that piece. */
export function pointingOf(tap: Tapped | null, byId: ReadonlyMap<number, BenchPiece>): { pointing: number; part: string } | null {
  const piece = tap ? byId.get(tap.piece) : undefined;
  if (!tap || !piece) return null;
  return markedOn(piece, tap)?.by === 'person' ? { pointing: tap.piece, part: tap.part } : null;
}
