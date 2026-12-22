// What the "What we're working on" list shows for each item of `GET /api/work`: pure, so it is tested without a page.
import type { WorkItem } from '../../api/types';
import { errandRef } from '../../components/parts/errandView.ts';

/** One word for where an item stands. */
export const STATE_WORD: Record<WorkItem['state'], string> = {
  running: 'Running',
  waiting_on_you: 'Waiting on you',
  open: 'Open',
  done: 'Done',
  stopped: 'Stopped',
  on_hold: 'On hold',
};

/** Where the item lives: a link (a bench in the workshop) or a part opened for it, drawn by `ref`; null when it is read
 * on the board itself. An errand opens its card: a one-shot one by its own id, an open-ended one by its first check. */
export type Where = { link: string } | { part: string; ref: string };

export function where(item: Pick<WorkItem, 'kind' | 'id' | 'errand_id'>): Where | null {
  if (item.kind === 'bench') return { link: `/project/${item.id}` };
  if (item.kind === 'errand') return { part: 'errand', ref: errandRef('errand', item.id) };
  if (item.kind === 'open_errand' && item.errand_id != null) return { part: 'errand', ref: errandRef('open_errand', item.errand_id) };
  return null;
}

export const KIND_WORD: Record<WorkItem['kind'], string> = { errand: 'Errand', open_errand: 'Errand, ongoing', standing_errand: 'Errand, standing', reminder: 'Reminder', bench: 'Project', watch: 'Watch', proposal: 'Waiting for your OK', action: 'Done on her own', kept_quiet: 'Kept quiet', signin_waiting: 'Sign-in', satellite_host: 'Voice satellite' };

/** The rows in the order the server sent them, with how many wait on the person (what the closed list says). */
export function waiting(items: readonly WorkItem[]): number {
  return items.filter((i) => i.state === 'waiting_on_you').length;
}
