// What a refused change says to the person who asked for it.
import type { Refusal } from '../../api/deviceWrites';

const SAYS: Record<Refusal, string> = {
  admin_only: 'Only an admin can change that.',
  refused: "A device of that kind can't take that.",
  not_found: 'That device is gone.',
  invalid: "Check what you entered and try again.",
  unavailable: "Can't reach her right now. Try again in a moment.",
  failed: "That didn't go through. Try again.",
};

export const said = (r: Refusal): string => SAYS[r];
