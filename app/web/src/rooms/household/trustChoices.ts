// The approvals' rows as the screen draws them: what asks first, what could, and why one cannot be taken off.
import type { TrustRow } from '../../api/types';

export type Pick = { kind: string; value: TrustRow['value'] };

const LOCKED: Record<NonNullable<TrustRow['locked']>, string> = {
  asks: 'She always asks you first.',
  irreversible: "This can't be undone, so she always asks first.",
};

/** Why a row that asks first cannot be taken off by the signed-in person; null when it can. */
export function lockedLine(row: TrustRow): string | null {
  if (row.locked) return LOCKED[row.locked];
  return row.can_loosen ? null : 'Only an admin, or the person who added this, can take it off.';
}

/** What asks first, in the order the server gave. */
export function asking(rows: TrustRow[]): TrustRow[] {
  return rows.filter((r) => r.value === 'offer');
}

/** What she does without asking, which can be made to ask first. */
export function addable(rows: TrustRow[]): TrustRow[] {
  return rows.filter((r) => r.value === 'act');
}

/** The whole choice a save sends: every row as it stands, with one kind set to `value`. */
export function picksWith(rows: TrustRow[], kind: string, value: TrustRow['value']): Pick[] {
  return rows.map((r) => ({ kind: r.kind, value: r.kind === kind ? value : r.value }));
}
