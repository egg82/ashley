// Removing a person and putting them back: the one being asked about, the removed as last read, whether they are shown,
// and why the last change did nothing. `reread` reads again whatever else lists people.
import { signal } from '@preact/signals';
import { getRemoved, previewRemoval, removePerson, restorePerson } from '../../api/removal.ts';
import type { Person, RemovalPreview, RemovedPerson } from '../../api/types';
import { SAID } from './removalWords.ts';

export type Asking = { person: Person; preview: RemovalPreview | 'reading' | 'unread' };
type Reread = () => Promise<unknown>;

export const asking = signal<Asking | null>(null);
/** True from a change's request until the lists are read again, so a second press cannot send it twice. */
export const working = signal(false);
export const refused = signal<{ id: number; text: string } | null>(null);
export const showRemoved = signal(false);
export const removed = signal<RemovedPerson[] | 'reading' | 'failed'>('reading');

export async function loadRemoved(): Promise<void> {
  try {
    removed.value = await getRemoved();
  } catch {
    removed.value = 'failed';
  }
}

export async function setShowRemoved(on: boolean): Promise<void> {
  showRemoved.value = on;
  removed.value = 'reading';
  if (on) await loadRemoved();
}

async function readAgain(reread: Reread): Promise<void> {
  await Promise.all([reread(), showRemoved.value ? loadRemoved() : null]);
}

/** Opens the confirmation and reads what removing them would touch. A refusal closes it and is said by their row. */
export async function ask(person: Person, reread: Reread): Promise<void> {
  refused.value = null;
  asking.value = { person, preview: 'reading' };
  let preview: Asking['preview'] = 'unread';
  try {
    const got = await previewRemoval(person.id);
    if (asking.value?.person.id !== person.id) return;
    if (typeof got === 'string') {
      asking.value = null;
      refused.value = { id: person.id, text: SAID[got] };
      await readAgain(reread);
      return;
    }
    preview = got;
  } catch {
    if (asking.value?.person.id !== person.id) return;
  }
  asking.value = { person, preview };
}

async function change(id: number, run: () => Promise<unknown>, reread: Reread): Promise<void> {
  if (working.value) return;
  working.value = true;
  refused.value = null;
  try {
    const got = await run();
    if (typeof got === 'string') refused.value = { id, text: SAID[got as keyof typeof SAID] };
  } catch {
    refused.value = { id, text: SAID.failed };
  }
  if (asking.value?.person.id === id) asking.value = null;
  await readAgain(reread);
  working.value = false;
}

export const remove = (id: number, reread: Reread): Promise<void> => change(id, () => removePerson(id), reread);
export const putBack = (id: number, reread: Reread): Promise<void> => change(id, () => restorePerson(id), reread);

export function forgetRemoval(): void {
  asking.value = null;
  refused.value = null;
  showRemoved.value = false;
  removed.value = 'reading';
}
