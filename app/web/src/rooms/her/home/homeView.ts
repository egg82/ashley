// What Home says about the person's day, from reads that already exist: the greeting by the hour, and the summary line's
// counts from the board's lanes and the house's attention. A count that cannot be read is null, never 0.
import type { WorkItem } from '../../../api/types';

export interface Summary {
  waiting: number | null;
  doing: number | null;
  /** "all clear", "N need you", or null when the house could not be read. */
  house: string | null;
}

/** Good morning until noon, afternoon until six, evening after; the first name when there is one. */
export function greeting(hour: number, name: string): string {
  const word = hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening';
  const first = name.trim().split(/\s+/)[0];
  return first ? `${word}, ${first}` : word;
}

/** The counts in each lane, or null for both while the board cannot be read. */
export function laneCounts(items: readonly WorkItem[], readable: boolean): Pick<Summary, 'waiting' | 'doing'> {
  if (!readable) return { waiting: null, doing: null };
  const count = (lane: string) => items.filter((i) => String(i.lane) === lane).length;
  return { waiting: count('waiting'), doing: count('doing') };
}

/** The house folded to one line: `said` is how many things need the person, "all clear" only when every part was read,
 *  null when nothing can be said; `unread` names the parts that could not be read, null when all were. */
export function houseLine(needs: number, unread: readonly string[]): { said: string | null; unread: string | null } {
  const said = needs ? `${needs} need${needs === 1 ? 's' : ''} you` : unread.length ? null : 'all clear';
  return { said, unread: unread.length ? `couldn't read ${unread.map((u) => u.toLowerCase()).join(', ')}` : null };
}
