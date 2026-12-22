// What says a result is one of several: "v2, from v1" on a version made from another (the "from v1" takes you to that one,
// under its own turn), and "newer: v3" on one a later version was made from (it takes you to that one).
import type { BenchPiece } from '../../api/types';
import { VersionChip } from './PieceFrame';
import { newerOf, olderOf, showPiece } from './versions';

export function VersionChips({ piece }: { piece: BenchPiece }) {
  const older = olderOf(piece);
  const newer = newerOf.value.get(piece.id);
  const first = piece.version_number <= 1;
  if (first && !newer) return null;
  return (
    <>
      {!first && (
        <VersionChip number={piece.version_number}
          from={older && <button class="vchip-go" type="button" onClick={() => showPiece(older.id)}>{`from v${older.version_number}`}</button>} />
      )}
      {newer && (
        <span class="vchip newer">
          {'newer: '}<button class="vchip-go" type="button" onClick={() => showPiece(newer.id)}>{`v${newer.version_number}`}</button>
        </span>
      )}
    </>
  );
}
