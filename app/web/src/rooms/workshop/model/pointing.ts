// What "this one" means when a message is sent on a bench: the piece open on its own (the Pocket's one-piece view). The
// talk takes it with each message (`talk.ts`).
import { signal } from '@preact/signals';

/** The piece open on its own: every message names it until it is closed. */
export const looking = signal<number | null>(null);

/** The piece a message sent now points at, if it is one of `ids`. */
export function takePointing(ids: ReadonlySet<number>): number | null {
  const at = looking.value;
  return at !== null && ids.has(at) ? at : null;
}
