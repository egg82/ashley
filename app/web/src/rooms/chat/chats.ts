// The person's loose chats as last read, for the sidebar's Recent chats and Home's "where you left off", and starting a new
// one. Read again whenever one of the chats' threads gets a turn.
import { signal } from '@preact/signals';
import { ApiError } from '../../api/client';
import { createChat, getChats } from '../../api/chats';
import type { ChatSummary } from '../../api/types';
import { onResync, onThreadTurn } from '../../session/live';
import { load as reloadSession } from '../../session/session';

export const chats = signal<readonly ChatSummary[]>([]);

/** How many chats the lists read: the sidebar shows the newest few of them. */
const RECENT = 12;

/** Reads the newest loose chats again, quietly: a failure leaves what is held. */
export async function loadChats(): Promise<void> {
  try {
    chats.value = (await getChats(RECENT, 'loose')).chats;
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) void reloadSession();
  }
}

/** Keeps `chats` current while something shows it; returns the stop. */
export function watchChats(): () => void {
  void loadChats();
  const off = [onThreadTurn((t) => t.startsWith('chat:') && void loadChats()), onResync(() => void loadChats())];
  return () => off.forEach((o) => o());
}

/** The path of chat `id`. */
export function chatPath(id: number): string {
  return `/chat/${id}`;
}

/** Makes a new chat and answers its id, or null when it was not made. */
export async function makeChat(): Promise<number | null> {
  try {
    const made = await createChat();
    chats.value = [made, ...chats.value.filter((c) => c.id !== made.id)];
    return made.id;
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) void reloadSession();
    return null;
  }
}

/** Makes a new chat and answers its path, or null when it was not made. */
export async function startChat(): Promise<string | null> {
  const made = await makeChat();
  return made === null ? null : chatPath(made);
}
