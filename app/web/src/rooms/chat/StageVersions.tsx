// Under the staged result's title on the bench view: which version it is, and the steps to the one it was made from and
// the newest made from it. Nothing for a result with no other version.
import type { BenchPiece } from '../../api/types';
import { chosen, pickOf, versionSays } from './stage';
import { newerOf, olderOf } from './versions';

/** `lead` is the newest result, the one the stage follows when nothing is picked. */
export function StageVersions({ piece, lead }: { piece: BenchPiece; lead: BenchPiece | null }) {
  const older = olderOf(piece);
  const newer = newerOf.value.get(piece.id);
  const says = versionSays(piece, older, newer);
  if (says === null) return null;
  const step = (to: BenchPiece | undefined, label: string) => (
    <button class="btn sm" type="button" disabled={!to} onClick={() => { if (to) chosen.value = pickOf(to.id, lead); }}>{label}</button>
  );
  return (
    <div class="gb-versions">
      <span class="vchip">{says}</span>
      {(older || newer) && <>{step(older, 'Earlier version')}{step(newer, 'Later version')}</>}
    </div>
  );
}
