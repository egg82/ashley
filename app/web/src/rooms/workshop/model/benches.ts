// The person's open benches as last read (Find reads them), what a bench allows (the kinds and limits, read once), and
// closing and reopening a bench.
import { signal } from '@preact/signals';
import { closeBench, getBenches, getWorkshopKinds, reopenBench } from '../../../api/benches';
import { ApiError } from '../../../api/client';
import type { BenchSummary, WorkshopKinds } from '../../../api/types';
import { load as reloadSession } from '../../../session/session';
import { roomReached } from '../../../shell/her/state';

export const benches = signal<readonly BenchSummary[]>([]);
/** What a bench allows, once read; null until then. */
export const rules = signal<WorkshopKinds | null>(null);

/** Whether `error` means she could not be reached, rather than that she refused; a 401 reloads the session. */
export function unreachable(error: unknown): boolean {
  if (!(error instanceof ApiError)) return true;
  if (error.status === 401) void reloadSession();
  return error.status === 503;
}

/** Reads what a bench allows, once a visit; a failure leaves it null and the next call tries again. */
export async function loadRules(): Promise<void> {
  if (rules.value) return;
  try {
    rules.value = await getWorkshopKinds();
  } catch (error) {
    unreachable(error);
  }
}

/** Reads the open benches again, quietly: a failure leaves what is held. */
export async function loadBenches(): Promise<void> {
  try {
    benches.value = (await getBenches()).benches;
    roomReached(true);
  } catch (error) {
    roomReached(!unreachable(error));
  }
}

/** Closes bench `id`; whether it closed. A closed bench leaves the open list for the closed one. */
export async function close(id: number): Promise<boolean> {
  try {
    const bench = await closeBench(id);
    benches.value = benches.value.filter((b) => b.id !== id);
    return true;
  } catch (error) {
    unreachable(error);
    return false;
  }
}

/** Reopens bench `id`; answers it, or null when it did not reopen. It leaves the closed list for the open one. */
export async function reopen(id: number): Promise<BenchSummary | null> {
  try {
    const bench = await reopenBench(id);
    void loadBenches();
    return bench;
  } catch (error) {
    unreachable(error);
    return null;
  }
}
