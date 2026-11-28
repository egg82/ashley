// Where a file dropped on the canvas is pinned: the screen point it landed on becomes a bench point through the camera,
// and each piece the drop made gets a pin there. Pure.
import type { Outcome } from './bench.ts';
import { toBench, type Cam, type View } from './camera.ts';
import type { Pt } from './mindmap.ts';
import { wholePt } from './placing.ts';

/** Bench units between the cards of one drop of several files, so they do not stack. */
const FAN = 28;

/** The bench point under client point `client`, for a viewport whose top-left sits at `corner` on the page. */
export function under(cam: Cam, view: View, corner: Pt, client: Pt): Pt {
  return toBench(cam, view, { x: client.x - corner.x, y: client.y - corner.y });
}

/** The pin for each piece an upload made, in the order uploaded: the first at `at`, the rest fanned down and right. */
export function dropPins(outcomes: readonly Outcome[], at: Pt): { piece: number; pin: Pt }[] {
  const made = outcomes.flatMap((o) => (o.ok && o.piece !== null ? [o.piece] : []));
  return made.map((piece, i) => ({ piece, pin: wholePt({ x: at.x + i * FAN, y: at.y + i * FAN }) }));
}
