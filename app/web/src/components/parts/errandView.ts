// What an errand's card shows, worked out from `ErrandCard` alone: pure, so it is tested without a page. Nothing here
// reads her words to decide anything; her brief and notes are shown as written.
import type { ErrandCard, ErrandCheck, WorkItem } from '../../api/types';
import { moment, whereLabel } from '../../rooms/memory/facts.ts';

export type ErrandKind = ErrandCard['kind'];

/** The ref an errand's part is drawn by: its kind and its id on `GET /api/work/errands/{kind}/{id}`. */
export function errandRef(kind: ErrandKind, id: number): string {
  return `${kind}:${id}`;
}

/** The kind and id a ref names; null for one that names no errand. */
export function refOf(ref: string | undefined): { kind: ErrandKind; id: number } | null {
  const found = /^(errand|open_errand):(\d+)$/.exec(ref ?? '');
  return found ? { kind: found[1] as ErrandKind, id: Number(found[2]) } : null;
}

/** The listed check the open-ended errand `ref` names is cancelled at; null for a finished one, and for one not listed. */
export function liveCheck(ref: string, listed: readonly WorkItem[]): number | null {
  const named = refOf(ref);
  if (named?.kind !== 'open_errand') return null;
  return listed.find((i) => i.kind === 'open_errand' && i.errand_id === named.id && i.state !== 'done')?.id ?? null;
}

/** One line of the card's checks: the early checks the prune took, a run of quiet checks folded to a count, a check
 * with what it did, or the next check still to come. */
export type CheckRow =
  | { row: 'pruned' }
  | { row: 'quiet'; times: readonly string[] }
  | { row: 'check'; check: ErrandCheck }
  | { row: 'next'; at: string };

function bare(c: ErrandCheck): boolean {
  return c.errand_steps.length === 0 && c.brought_up.length === 0 && !c.notes;
}

/** The checks oldest first, each run of quiet ones that did nothing folded into one row, and a last check still to
 * come as the next one. */
export function checkRows(card: ErrandCard, now = new Date()): CheckRow[] {
  const rows: CheckRow[] = card.earlier_pruned ? [{ row: 'pruned' }] : [];
  card.errand_checks.forEach((c, i) => {
    const last = rows[rows.length - 1];
    if (c.judged_quiet && bare(c)) {
      if (last?.row === 'quiet') rows[rows.length - 1] = { row: 'quiet', times: [...last.times, c.at] };
      else rows.push({ row: 'quiet', times: [c.at] });
    } else if (i === card.errand_checks.length - 1 && bare(c) && !c.told && new Date(c.at) > now) {
      rows.push({ row: 'next', at: c.at });
    } else {
      rows.push({ row: 'check', check: c });
    }
  });
  return rows;
}

/** "Nov 28 17:00" for the household's wall-clock `YYYY-MM-DDTHH:MM`, read as it is written. */
export function wallClock(local: string, now = new Date()): string {
  const [day = '', time = ''] = local.split('T');
  const [y, mo, d] = day.split('-').map(Number);
  const [h, mi] = time.split(':').map(Number);
  return moment(new Date(y!, mo! - 1, d!, h!, mi!).toISOString(), now);
}

const STATE: Record<NonNullable<ErrandCard['state']>, string> = {
  due: 'Not started yet',
  running: 'Working on it now',
  done: 'Done',
  given_up: "She couldn't finish it",
};

/** The card's foot: where a one-shot errand stands and whether its result was told; for an open-ended one, when she
 * last told the person something. */
export function footOf(card: ErrandCard, now = new Date()): string | null {
  if (card.kind === 'errand') {
    if (!card.state) return null;
    if (card.state !== 'done') return STATE[card.state];
    if (!card.told_at) return 'Done · not told yet';
    const where = card.told_in && whereLabel(card.told_in);
    return `Done · told you ${moment(card.told_at, now)}${where ? ` ${where}` : ''}`;
  }
  const told = card.errand_checks.filter((c) => c.told).pop();
  return told ? `Last told you ${moment(card.told_at ?? told.at, now)}` : 'Nothing told yet';
}
