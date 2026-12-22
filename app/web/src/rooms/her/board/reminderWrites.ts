// The board's two reminder writes, with how each ended: setting a reminder and choosing the method that makes a
// repeating one a standing errand. A write that went through reads the board again.
import { signal } from '@preact/signals';
import { createReminder, setReminderMethod } from '../../../api/board';
import { getWorkshopKinds } from '../../../api/benches';
import { ApiError } from '../../../api/client';
import type { ReminderRequest } from '../../../api/types';
import { load as reloadSession } from '../../../session/session';
import { loadWork } from '../../../session/work';

/** The household's kinds of work a standing errand can name, as last read; empty until read or when they cannot be. */
export const kinds = signal<{ name: string; label: string }[]>([]);
/** How a write ended: `refused` is a 422 (the reminder or method cannot be set as asked), `gone` a 404. */
export type Written = 'ok' | 'refused' | 'gone' | 'unreachable' | 'failed';

function outcomeOf(error: unknown): Written {
  if (!(error instanceof ApiError)) return 'unreachable';
  if (error.status === 401) void reloadSession();
  if (error.status === 422) return 'refused';
  if (error.status === 404) return 'gone';
  return error.status === 503 ? 'unreachable' : 'failed';
}

export async function loadKinds(): Promise<void> {
  try {
    kinds.value = (await getWorkshopKinds()).work_kinds;
  } catch {
    kinds.value = [];
  }
}

async function written(write: () => Promise<unknown>): Promise<Written> {
  try {
    await write();
  } catch (error) {
    const outcome = outcomeOf(error);
    if (outcome === 'gone') void loadWork();
    return outcome;
  }
  void loadWork();
  return 'ok';
}

export const create = (body: ReminderRequest): Promise<Written> => written(() => createReminder(body));

/** Sets reminder `id`'s method, or clears it with null. */
export const setMethod = (id: number, method: string | null): Promise<Written> => written(() => setReminderMethod(id, method));
