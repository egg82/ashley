// A bench's kinds of work as chips: what adding or taking one off makes of the list, and which kinds are still offered.
import type { WorkKind } from '../../../api/types';

/** `work` with `kind` last, or null when it is already there or the bench carries `cap` kinds. */
export function added(work: string[], kind: string, cap: number): string[] | null {
  return null;
}

/** `work` without `kind`. */
export function removed(work: string[], kind: string): string[] {
  return work;
}

/** The household's kinds that are not on the bench, to offer as chips to add. */
export function offered(all: WorkKind[], work: string[]): WorkKind[] {
  return all;
}
