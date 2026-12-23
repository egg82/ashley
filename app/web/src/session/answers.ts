// The taps on waiting proposals, shared by every screen that draws Agree and No thanks: what each is doing, and what it
// came to. A taken or refused proposal leaves the server's list, so what was said of it is kept here, with the row or
// errand line it was tapped on, until the next sign-in.
import { signal } from '@preact/signals';
import { agreeTo, declineTo } from '../api/agree';
import { ApiError } from '../api/client';
import type { WorkItem } from '../api/types';
import { whyNotAgreed } from '../rooms/her/agreeWhy';
import { outcomeLine } from '../rooms/her/receipts.ts';
import { readGlance } from './house';
import { load as reloadSession } from './session';

export type Tap = 'agree' | 'decline';

/** Where a tap was made, so that what it came to can still be drawn there: a board row and its place among the rows shown, or a
 * line of an errand's card. */
export type Tapped = { row?: { item: WorkItem; at: number }; errand?: { ref: string; summary: string } };

/** `settled` is that nothing is left to tap: it was taken, or refused for good. */
export type Answer = Tapped & { working: Tap | null; note: string | null; alert: boolean; settled: boolean };

export const answers = signal<ReadonlyMap<number, Answer>>(new Map());

function keep(proposal: number, answer: Answer): void {
  answers.value = new Map(answers.value).set(proposal, answer);
}

/** `item`'s row and where it shows now, to be passed to `answerTap`; `listed` is the server's list. */
export function placed(item: WorkItem, listed: readonly WorkItem[]): { item: WorkItem; at: number } {
  return { item, at: withAnswered(listed).findIndex((i) => i.kind === item.kind && i.id === item.id) };
}

/** Agrees to or declines `proposal` once; true when it was taken. */
export async function answerTap(proposal: number, tap: Tap, on: Tapped = {}): Promise<boolean> {
  if (answers.value.get(proposal)?.working) return false;
  keep(proposal, { ...on, working: tap, note: null, alert: false, settled: false });
  try {
    const { agreed } = await (tap === 'agree' ? agreeTo : declineTo)({ proposal_id: proposal });
    const alert = agreed.interrupted || agreed.carried.some((c) => c.status === 'failed' || c.status === 'not_run');
    keep(proposal, { ...on, working: null, note: outcomeLine(agreed), alert, settled: true });
    void readGlance();
    return true;
  } catch (error) {
    const status = error instanceof ApiError ? error.status : undefined;
    if (status === 401) void reloadSession();
    const note = whyNotAgreed(status, error instanceof ApiError ? error.code : undefined);
    keep(proposal, { ...on, working: null, note, alert: true, settled: status === 409 });
    return false;
  }
}

/** Whether `item` is a proposal with nothing left to tap, which a lane no longer counts. */
export function answered(item: WorkItem): boolean {
  return item.kind === 'proposal' && answers.value.get(item.id)?.settled === true;
}

/** `items` with each answered row the server no longer lists back in its place. */
export function withAnswered(items: readonly WorkItem[]): WorkItem[] {
  const shown = [...items];
  const gone = [...answers.value].flatMap(([id, { row, settled }]) => (
    row && settled && !items.some((i) => i.kind === 'proposal' && i.id === id) ? [row] : []));
  for (const row of gone.sort((a, b) => a.at - b.at)) shown.splice(row.at, 0, row.item);
  return shown;
}

export function forgetAnswers(): void {
  answers.value = new Map();
}
