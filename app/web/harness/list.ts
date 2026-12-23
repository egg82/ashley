// The list cases the kiosk harness answers a glance with, by `?list=`: `several`, `many` past the bound, `long` items and
// name, `none` open, `unread` a list that could not be read, `unpicked` and `unconnected`.
import type { KioskGlance, KioskList } from '../src/api/types';

const shown = (open_items: string[], more_open = 0, title = 'Shopping'): { shared_list_state: 'shown'; shared_list: KioskList } =>
  ({ shared_list_state: 'shown', shared_list: { title, open_items, more_open } });
const bare = (shared_list_state: KioskGlance['shared_list_state']) => ({ shared_list_state, shared_list: null });

const SEVERAL = ['Oat milk', 'Bin bags', 'Rye bread', 'Washing-up liquid'];
const LONG = `The good olive oil from the shop by the station, not the supermarket one, ${'and only if it is the dark bottle, '.repeat(4)}`;

export const LISTS = {
  several: shown(SEVERAL),
  many: shown([...SEVERAL, 'Eggs', 'Tinned tomatoes', 'Coffee', 'Dishwasher salt'], 6),
  long: shown([LONG, `<b>not bold</b> ${'Averylongunbrokennameofathing'.repeat(3)}`, ...SEVERAL], 0,
    'Things for the weekend away and the week after it'),
  none: shown([]),
  unread: bare('unknown'),
  unpicked: bare('not_picked'),
  unconnected: bare('not_connected'),
};

/** `list`'s case as a glance's two fields; none picked unless named. */
export function listOf(list: string | null) {
  return LISTS[(list ?? '') as keyof typeof LISTS] ?? LISTS.unpicked;
}
