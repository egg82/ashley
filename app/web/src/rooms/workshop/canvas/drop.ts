// A file dropped on the canvas is pinned where it was dropped: each new piece the drop made gets one move that pins it
// there (the move a drag sends, `pinDrag.ts`).
import { detail, type Outcome } from '../model/bench';
import { dropPins } from '../model/dropPin';
import type { Pt } from '../model/mindmap';
import { sendPlace } from './pinDrag';

/** Answers the bench point under a client point, or null while the canvas is not drawn. */
export type Locate = (client: Pt) => Pt | null;

/** Pins what `outcomes` made at `at`; call once the bench has been read back with those pieces. */
export function pinDropped(outcomes: readonly Outcome[], at: Pt): void {
  for (const { piece, pin } of dropPins(outcomes, at)) {
    const found = detail.value?.pieces.find((p) => p.id === piece);
    if (found) sendPlace(found, { pin });
  }
}
