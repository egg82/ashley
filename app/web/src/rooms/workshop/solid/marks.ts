// The markers a chat's bench view puts on a model's parts ("this one"): absent everywhere else, so a model elsewhere
// draws as it always has. `marked` is the part that is "this one" now; `pick` is the person's tap on a marker.
import { createContext } from 'preact';

export interface PartMarks {
  marked: string | null;
  pick(part: string): void;
}

export const PartMarking = createContext<PartMarks | null>(null);
