// A checklist piece's body (`workshop/checklist.py`) as a list to tick: the items by heading, how many are done, and the
// marks a person's ticks lay over the body until it has caught up with them.
import type { Outcome } from '../model/bench';

export type Why = Extract<Outcome, { ok: false }>['why'];

export interface Item {
  id: number;
  text: string;
  done: boolean;
  group?: string;
  how_much?: string;
}

function itemOf(raw: unknown): Item | null {
  if (!raw || typeof raw !== 'object') return null;
  const { id, text, done, group, how_much } = raw as Record<string, unknown>;
  if (typeof id !== 'number' || typeof text !== 'string' || typeof done !== 'boolean') return null;
  return { id, text, done, group: typeof group === 'string' ? group : undefined, how_much: typeof how_much === 'string' ? how_much : undefined };
}

/** The items `body` holds, none for an empty one; null when it is not the shape of a checklist. */
export function itemsOf(body: string): Item[] | null {
  if (!body.trim()) return [];
  try {
    const got: unknown = JSON.parse(body);
    const raw = got && typeof got === 'object' ? (got as { items?: unknown }).items : null;
    if (!Array.isArray(raw)) return null;
    const items = raw.map(itemOf);
    return items.every((i): i is Item => i !== null) ? items : null;
  } catch {
    return null;
  }
}

/** A tick this page made: on its way, taken (as command `seq`), or not taken. `want` is what the person last asked for. */
export type Mark =
  | { phase: 'sending'; want: boolean }
  | { phase: 'sent'; want: boolean; seq: number }
  | { phase: 'refused'; want: boolean; why: Why };

/** Whether `item` shows as done, on a body last changed by command `changedBy`. */
export function doneNow(item: Item, mark: Mark | undefined, changedBy: number): boolean {
  if (mark?.phase === 'sending') return mark.want;
  if (mark?.phase === 'sent' && changedBy < mark.seq) return mark.want;
  return item.done;
}

export interface Group {
  /** The heading; null for the items under none. */
  name: string | null;
  open: Item[];
  done: Item[];
}

/** The items by heading, those under none first (under a heading they would read as part of it), then headings in the
 * order they first appear, each split by `done`. */
export function groupsOf(items: readonly Item[], done: (item: Item) => boolean): Group[] {
  const groups = new Map<string | null, Group>();
  for (const item of items) {
    const name = item.group ?? null;
    const group = groups.get(name) ?? { name, open: [], done: [] };
    groups.set(name, group);
    (done(item) ? group.done : group.open).push(item);
  }
  return [...groups.values()].sort((a, b) => Number(a.name !== null) - Number(b.name !== null));
}

export function countOf(groups: readonly Group[]): { done: number; total: number } {
  const done = groups.reduce((n, g) => n + g.done.length, 0);
  return { done, total: done + groups.reduce((n, g) => n + g.open.length, 0) };
}

export interface Marks {
  get: () => Mark | undefined;
  set: (mark: Mark | undefined) => void;
}

/** What the server said to one tick: taken as command `seq`, or why not. */
export type Answer = { seq: number } | { why: Why };

/** Failures that say nothing about the list, so asking again may work. */
export const retryable = (why: Why): boolean => why === 'unreachable' || why === 'failed';

/** Asks for one item to be `done`. One request per item is in flight at a time: a press while it is only changes what
 * is wanted, and the last wanted value is sent after it. */
export async function tick(marks: Marks, done: boolean, changedBy: number, send: (done: boolean) => Promise<Answer>): Promise<void> {
  const busy = marks.get()?.phase === 'sending';
  marks.set({ phase: 'sending', want: done });
  if (busy) return;
  let sent = done;
  for (;;) {
    const answer = await send(sent);
    const want = marks.get()?.want ?? sent;
    const why = 'why' in answer && answer.why !== 'already_ticked' ? answer.why : null;
    if (why !== null) {
      // A definite refusal of a value the person has since taken back leaves nothing to say.
      marks.set(want !== sent && !retryable(why) ? undefined : { phase: 'refused', want, why });
      return;
    }
    if (want === sent) {
      // `already_ticked` names no command: the body shown is older than the change that made it so.
      marks.set({ phase: 'sent', want, seq: 'seq' in answer ? answer.seq : changedBy + 1 });
      return;
    }
    sent = want;
  }
}
