// What started something she did on her own, named from data already on the board: the watch, bench or errand its
// `cause` points at when that is in the same list, else what kind of thing it was. Never a guess at more.
import type { WorkItem } from '../../../api/types';

type Cause = NonNullable<WorkItem['cause']>;

const POINTS_AT: Partial<Record<Cause['kind'], readonly WorkItem['kind'][]>> = {
  watch: ['watch'],
  bench: ['bench'],
  open_errand: ['open_errand'],
  standing_errand: ['standing_errand'],
  errand: ['errand'],
};

const KIND_WORDS: Record<Cause['kind'], string> = {
  wake: 'something happening at home',
  reminder: 'a reminder',
  open_errand: 'an errand',
  standing_errand: 'a standing errand',
  errand: 'an errand you asked for',
  watch: 'a watch',
  bench: 'a change to your pieces',
  turn: 'your message, where she read text from outside the household',
};

/** An errand's cause names its errand (`errand_id`); every other cause names the item's own id. */
const errandCause = (cause: Cause): boolean => cause.kind === 'open_errand' || cause.kind === 'standing_errand';

/** The cause in words, or null when the item has none. */
export function causeLine(item: WorkItem, all: readonly WorkItem[]): string | null {
  const cause = item.cause;
  if (!cause) return null;
  const kinds = POINTS_AT[cause.kind];
  const named = kinds && all.find((i) => (errandCause(cause) ? i.errand_id : i.id) === cause.id && kinds.includes(i.kind));
  return named ? named.title : KIND_WORDS[cause.kind] ?? null;
}
