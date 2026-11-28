// What the "What we're working on" list shows for each item of `GET /api/work`: pure, so it is tested without a page.
import type { WorkItem } from '../../api/types';

/** One word for where an item stands. */
export const STATE_WORD: Record<WorkItem['state'], string> = {
  running: 'Running',
  waiting_on_you: 'Waiting on you',
  open: 'Open',
  done: 'Done',
  stopped: 'Stopped',
  on_hold: 'On hold',
};

/** Where the item lives, for a link: a bench in the workshop; everything else is read on the board itself and has none. */
export function where(item: Pick<WorkItem, 'kind' | 'id'>): string | null {
  if (item.kind === 'bench') return `/workshop/${item.id}`;
  return null;
}

export const KIND_WORD: Record<WorkItem['kind'], string> = { errand: 'Errand', open_errand: 'Errand, ongoing', standing_errand: 'Errand, standing', reminder: 'Reminder', bench: 'Bench', watch: 'Watch', proposal: 'Waiting for your OK', action: 'Done on her own', kept_quiet: 'Kept quiet' };

/** The rows in the order the server sent them, with how many wait on the person (what the closed list says). */
export function waiting(items: readonly WorkItem[]): number {
  return items.filter((i) => i.state === 'waiting_on_you').length;
}
