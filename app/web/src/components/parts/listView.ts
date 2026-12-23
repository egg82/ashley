// What the shared list part says: pure, so it is tested without a page. None picked, not connected, unreadable and
// empty are four different things.
import type { KioskGlance, KioskList } from '../../api/types';

/** The picked list as the glance gave it: `state` is absent from a server older than this page. */
export interface ListRead {
  state: KioskGlance['shared_list_state'] | undefined;
  list: KioskList | null | undefined;
}

export type ListView =
  | { state: 'reading' }
  | { state: 'unknown' }
  | { state: 'not_picked' }
  | { state: 'not_connected' }
  | { state: 'empty'; title: string }
  | { state: 'items'; title: string; rows: readonly string[]; more: string | null };

/** `read` is undefined before the glance is read and null when it could not be. */
export function listView(read: ListRead | null | undefined): ListView {
  if (read === undefined) return { state: 'reading' };
  if (read?.state === 'not_picked' || read?.state === 'not_connected') return read.state === 'not_picked' ? { state: 'not_picked' } : { state: 'not_connected' };
  if (read?.state !== 'shown' || !read.list) return { state: 'unknown' };
  const { title, open_items, more_open } = read.list;
  if (!open_items.length) return { state: 'empty', title };
  return { state: 'items', title, rows: open_items, more: more_open > 0 ? `and ${more_open} more` : null };
}
