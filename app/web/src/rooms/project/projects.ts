// The projects: each open bench with a title, its chats (read when one is on show, for its page and the sidebar's tree),
// starting a chat in one, renaming the one on show, and opening a new one by its title. The projects' own list is `workshop/model/benches.ts`.
import { signal } from '@preact/signals';
import { getBench, openBench } from '../../api/benches';
import { ApiError } from '../../api/client';
import { createChat, getChats } from '../../api/chats';
import type { ChatSummary } from '../../api/types';
import { onBenchChanged, onResync, onThreadTurn } from '../../session/live';
import { load as reloadSession } from '../../session/session';
import { apply } from '../workshop/model/bench';
import { loadBenches } from '../workshop/model/benches';
import { chatPath } from '../chat/chats';

/** The chats of each project last read, newest activity first. */
export const projectChats = signal<ReadonlyMap<number, readonly ChatSummary[]>>(new Map());
/** Whether the chats of project `id` have been read yet. */
export const chatsRead = signal<ReadonlySet<number>>(new Set());

const LIMIT = 50;

/** The path of project `id`'s page. */
export function projectPath(id: number): string {
  return `/project/${id}`;
}

function fail(error: unknown): void {
  if (error instanceof ApiError && error.status === 401) void reloadSession();
}

/** Reads project `id`'s chats again, quietly: a failure leaves what is held. */
export async function loadProjectChats(id: number): Promise<void> {
  try {
    const got = (await getChats(LIMIT, String(id))).chats;
    projectChats.value = new Map(projectChats.value).set(id, got);
    chatsRead.value = new Set(chatsRead.value).add(id);
  } catch (error) {
    fail(error);
  }
}

/** Where bench `id`'s project page goes instead: the chat of a bench that is not listed as a project, with the anchor
 * `hash` kept. Null when the page stays: a listed project, or a bench whose chat is gone or did not read. The bench is
 * read here, since the one a page holds may be from before it was made a project. */
export async function chatInstead(id: number, hash: string): Promise<string | null> {
  try {
    if ((await getBench(id)).bench.bench_listed) return null;
    const chat = (await getChats(1, String(id))).chats[0];
    return chat ? `${chatPath(chat.id)}${hash}` : null;
  } catch (error) {
    fail(error);
    return null;
  }
}

/** Keeps project `id`'s chats current while something shows them; returns the stop. */
export function watchProjectChats(id: number): () => void {
  void loadProjectChats(id);
  const read = () => void loadProjectChats(id);
  const off = [onThreadTurn((t) => t.startsWith('chat:') && read()), onBenchChanged(read), onResync(read)];
  return () => off.forEach((o) => o());
}

/** Makes a chat in project `id` and answers its id, or null when it was not made. The lists are left as they were:
 * `rereadProject` reads them again. */
export async function makeChatIn(id: number): Promise<number | null> {
  try {
    return (await createChat(id)).id;
  } catch (error) {
    fail(error);
    return null;
  }
}

/** Reads again what counts project `id`'s chats: its own list and the projects' list. */
export function rereadProject(id: number): void {
  void loadProjectChats(id);
  void loadBenches();
}

/** Starts a chat in project `id` and answers its path, or null when it was not made. */
export async function startChatIn(id: number): Promise<string | null> {
  const made = await makeChatIn(id);
  if (made === null) return null;
  rereadProject(id);
  return chatPath(made);
}

/** Renames the open project; whether it took. */
export async function renameProject(title: string): Promise<boolean> {
  const took = (await apply({ type: 'rename', title })).ok;
  if (took) void loadBenches();
  return took;
}

/** Opens a project called `title` and answers its path, or null when it did not open. */
export async function openProject(title: string): Promise<string | null> {
  try {
    const made = await openBench({ title });
    void loadBenches();
    return projectPath(made.id);
  } catch (error) {
    fail(error);
    return null;
  }
}
