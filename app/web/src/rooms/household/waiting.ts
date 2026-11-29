// The sign-ins waiting to be let in as last read, whether the dismissed ones are shown, and what the last change came to.
import { signal } from '@preact/signals';
import { addPerson, getWaiting, mapWaiting, putDismissed } from '../../api/people';
import type { WaitingSignin } from '../../api/types';
import { loadWork } from '../../session/work';
import { loadPeople, peopleSaid } from './people';

export const waiting = signal<WaitingSignin[]>([]);
export const showDismissed = signal(false);
/** True from a change's request until the lists are read again, so a double press cannot send it twice. */
export const busy = signal(false);

export async function loadWaiting(): Promise<void> {
  try {
    waiting.value = await getWaiting(showDismissed.value);
  } catch {
    waiting.value = [];
  }
}

export async function setShowDismissed(on: boolean): Promise<void> {
  showDismissed.value = on;
  await loadWaiting();
}

/** Runs one admin change, says why when it did nothing, and reads both lists again either way. */
async function change(run: () => Promise<unknown>): Promise<void> {
  busy.value = true;
  peopleSaid.value = null;
  try {
    const got = await run();
    if (got === 'admin_only') peopleSaid.value = 'admin_only';
    else if (got === 'not_found') peopleSaid.value = 'gone';
  } catch {
    peopleSaid.value = 'failed';
  }
  await Promise.all([loadPeople(), loadWaiting(), loadWork()]);
  busy.value = false;
}

export const newPerson = (name: string): Promise<void> => change(() => addPerson(name.trim()));
export const letIn = (id: string, who: { person_id: number } | { name: string }): Promise<void> =>
  change(() => mapWaiting(id, 'name' in who ? { name: who.name.trim() } : who));
export const notOurs = (id: string, dismissed: boolean): Promise<void> => change(() => putDismissed(id, dismissed));
