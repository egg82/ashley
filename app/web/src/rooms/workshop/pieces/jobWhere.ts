/** Where a job piece's job was handed off and why. `placed_by` is the slug of the rule that placed it and `why` her own
 * line; a job made before these were kept has none of the fields. */
export type Handoff = { machine?: string | null; placed_by?: string | null; why?: string | null; estimate_minutes?: number | null };

const RULES: Record<string, string> = { named: 'She chose this machine', first_made: 'Your first machine', free_fit: 'Free, and has what it needs', busy_fit: 'Has what it needs, though busy', fit_busy_unknown: 'Has what it needs; couldn’t say if it was busy' };

/** The card's rows: the place, the rule and her line, and her estimate; null when the job kept none of it. An estimate
 * she left out is said to be missing, never a number. */
export function whereOf(job: Handoff): { where: string | null; rule: string | null; why: string | null; time: string } | null {
  if (!job.placed_by) return null;
  return {
    where: job.placed_by === 'sandbox' ? 'Her own sandbox' : job.machine ?? null,
    rule: RULES[job.placed_by] ?? null,
    why: job.why ?? null,
    time: job.estimate_minutes == null ? 'No estimate' : `About ${job.estimate_minutes} min, by her estimate`,
  };
}

/** Whether a job's card shows the session it runs in: a Claude Code job while it has one that goes on, and never where
 *  the card is drawn to be photographed. */
export function showsSession(job: { job: number | null; worker: string; state: string }, photographed: boolean): job is { job: number; worker: string; state: string } {
  return !photographed && job.job !== null && job.worker === 'claude_code' && (job.state === 'running' || job.state === 'blocked');
}
