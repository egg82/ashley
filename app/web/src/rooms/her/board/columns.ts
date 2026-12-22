// The board page's two columns from `GET /api/work`: what waits on the person and what she is doing and did on her own
// on the left; reminders, what she did and has not told, what she kept quiet and what needs a sign-in or a host on the
// right. A reminder is read by its kind, wherever its lane puts it; the setup items (`needs.ts`) by their kinds. The
// short list is the `waiting` and `doing` lanes only. A lane the client does not know yet still shows, last on the right.
import type { WorkItem } from '../../../api/types';
import { setupKind } from '../../../shell/setup/needs.ts';
import { laneName, SHORT_LANES, type Lane } from './lanes.ts';

export type Columns = { left: Lane[]; right: Lane[] };

const REMINDER_KINDS: readonly WorkItem['kind'][] = ['reminder', 'standing_errand'];
const LEFT = [['waiting', 'Waiting on you'], ['doing', "She's doing"], ['on_her_own', 'On her own lanes']] as const;
const RIGHT = [['reminders', 'Reminders'], ['done_untold', 'Done, not yet told'], ['kept_quiet', 'Kept quiet'], ['needs', 'Needs you']] as const;

/** The section an item sits in: its lane, except reminders and setup items, which have their own. */
function sectionOf(item: WorkItem): string {
  if (setupKind(item.kind)) return 'needs';
  if (REMINDER_KINDS.includes(item.kind)) return 'reminders';
  const lane = String(item.lane);
  return lane === 'would_like' ? 'on_her_own' : lane;
}

export function columns(items: readonly WorkItem[], short: boolean): Columns {
  const by = new Map<string, WorkItem[]>();
  for (const item of items) {
    if (short && !(SHORT_LANES as readonly string[]).includes(String(item.lane))) continue;
    const key = short ? String(item.lane) : sectionOf(item);
    by.set(key, [...(by.get(key) ?? []), item]);
  }
  const make = (key: string, name: string, tiles: boolean): Lane[] => (by.has(key) ? [{ lane: key, name, items: by.get(key)!, tiles }] : []);
  if (short) return { left: make('waiting', LEFT[0][1], true), right: make('doing', LEFT[1][1], true) };
  const known = new Set<string>([...LEFT, ...RIGHT].map(([k]) => k));
  const more = [...by.keys()].filter((k) => !known.has(k)).flatMap((k) => make(k, laneName(k), false));
  return {
    left: LEFT.flatMap(([k, name]) => make(k, name, true)),
    right: [...RIGHT.flatMap(([k, name]) => make(k, name, k === 'needs')), ...more],
  };
}
