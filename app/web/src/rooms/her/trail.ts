// Where her searches on a turn looked, as the words of one line. Pure, so it is tested without a page.
import type { SearchedSource } from '../../api/types';
import { GROUPS, SOURCE } from '../../components/parts/findView.ts';

export interface Trail {
  /** The sources that answered, each with its count; null when none did. */
  looked: string | null;
  /** The sources no search could reach, and those one of several could not; null when every search reached all. */
  unreached: string | null;
}

export const list = (names: readonly string[], last: 'and' | 'or'): string =>
  (names.length < 2 ? names.join('') : `${names.slice(0, -1).join(', ')} ${last} ${names.at(-1)}`);

export function trailOf(searched: readonly SearchedSource[]): Trail {
  // A source this build has no name for is left out.
  const known = GROUPS.flatMap((g) => searched.filter((s) => s.find_source === g.kind));
  const looked = known.flatMap((s) => (s.found_count === null ? [] : [`${SOURCE[s.find_source]} (${s.found_count || 'none'})`]));
  const never = known.filter((s) => s.found_count === null).map((s) => SOURCE[s.find_source]);
  const once = known.filter((s) => s.found_count !== null && s.missed).map((s) => SOURCE[s.find_source]);
  const unreached = [
    never.length ? `Couldn't reach ${list(never, 'or')}.` : '',
    once.length ? `Couldn't reach ${list(once, 'or')} every time.` : '',
  ].filter(Boolean).join(' ');
  return { looked: looked.length ? `Looked in ${list(looked, 'and')}.` : null, unreached: unreached || null };
}
