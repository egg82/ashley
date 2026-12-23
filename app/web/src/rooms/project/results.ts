// What a project holds, for its page's Results: the newest version of each thing on it, the last changed first, however it got
// there (made in a chat, put there by her on her own, or added by the person), so nothing on a project depends on a chat to be seen.
import type { BenchPiece } from '../../api/types';
import { chainOf } from '../saved/row';

export function newestResults(pieces: readonly BenchPiece[]): BenchPiece[] {
  return pieces.filter((p) => chainOf(p, pieces, [])[0]?.id === p.id)
    .sort((a, b) => Date.parse(b.changed_at) - Date.parse(a.changed_at) || b.id - a.id);
}
