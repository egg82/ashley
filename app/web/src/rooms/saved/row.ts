// What a saved row says and lists, worked out from its bench's pieces: the line under the title, the versions of the piece
// it shows, and where a press on the row or on one of them goes.
import type { BenchPiece } from '../../api/types';
import { moment } from '../memory/facts';
import { piecePath } from '../project/piecePath';
import type { Kept } from './saved';

export interface Version {
  id: number;
  number: number;
  /** "Made 09:30", or "Changed …" when the piece has changed since it was added, which is all the bench's read dates. */
  when: string;
  archived: boolean;
}

/** Every version of `piece` on the layout or the shelf, the last made first: the pieces that reach the same first one by
 * `version_of`, the branches included. A first version that was removed still joins the pieces made from it. */
export function chainOf(piece: BenchPiece, layout: readonly BenchPiece[], shelf: readonly BenchPiece[]): Version[] {
  const all = [...layout, ...shelf];
  const byId = new Map(all.map((p) => [p.id, p]));
  const first = (from: BenchPiece): number => {
    const seen = new Set<number>();
    let at = from;
    while (at.version_of !== null && !seen.has(at.id)) {
      seen.add(at.id);
      const older = byId.get(at.version_of);
      if (!older) return at.version_of;
      at = older;
    }
    return at.id;
  };
  const mine = first(piece);
  return all.filter((p) => first(p) === mine).sort((a, b) => b.id - a.id).map((p) => ({
    id: p.id,
    number: p.version_number,
    when: `${p.changed_by === p.id ? 'Made' : 'Changed'} ${moment(p.changed_at)}`,
    archived: shelf.includes(p),
  }));
}

/** "3D model · v2 · Latest": a row shows the newest version of what was saved, whichever version the save was made on. No
 * number for a piece that has no other version. */
export function lineOf(kind: string, number: number, versions: number): string {
  return [kind, ...(versions > 1 || number > 1 ? [`v${number}`] : []), 'Latest'].join(' · ');
}

/** Where the row's piece is opened: its chat at the piece, else its project's page. */
export function openAt(k: Kept): string {
  return k.chat === null ? `/project/${k.save.bench_id}` : `/chat/${k.chat}#piece-${k.save.newest_id}`;
}

/** Where version `id` of the row's piece is drawn; only an older one costs a read. */
export async function pathTo(k: Kept, id: number): Promise<string> {
  return id === k.save.newest_id ? openAt(k) : piecePath(k.save.bench_id, id);
}
