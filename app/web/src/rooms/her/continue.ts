// "Continue as a chat", under a conversation in her stream: when it is offered, and the press. Once continued the stream
// no longer carries the conversation on, so it reads back among the earlier ones, linking to its chat.
import { signal } from '@preact/signals';
import { ApiError } from '../../api/client';
import { continueAsChat } from '../../api/chats';
import { load as reloadSession } from '../../session/session';
import { chatPath, loadChats } from '../chat/chats';
import type { Line } from './overlay';

/** What the server's read says of a conversation: the chat it is in, and whether it can be continued as one. */
export interface Standing {
  chat_id: number | null;
  continuable: boolean;
}

type Said = Pick<Line, 'author' | 'follows' | 'working'>;

/** What shows under a conversation: the link to its chat, the offer to continue it, or nothing. It is offered once the
 * person has said something in it and her answer is the last line, and not while she is still on it. */
export function under({ chat_id, continuable }: Standing, lines: readonly Said[], busy: boolean): { chat: string } | 'offer' | null {
  if (chat_id != null) return { chat: chatPath(chat_id) };
  if (!continuable || busy || lines.some((l) => l.working) || !lines.some((l) => l.author === 'person')) return null;
  const last = lines.filter((l) => l.author !== 'household').at(-1);
  return last?.author === 'ashley' && !last.follows ? 'offer' : null;
}

/** The conversations a press is running for, and those whose last press failed. */
export const continuing = signal<ReadonlySet<number>>(new Set());
export const failed = signal<ReadonlySet<number>>(new Set());

const without = (all: ReadonlySet<number>, id: number) => new Set([...all].filter((i) => i !== id));

/** Forgets the failures shown; the room is being entered. */
export function continueReset(): void {
  failed.value = new Set();
}

/** Continues conversation `id` as a chat and hands `open` its path; does nothing while a press for it is running. */
export async function carryOn(id: number, open: (path: string) => void): Promise<void> {
  if (continuing.value.has(id)) return;
  continuing.value = new Set([...continuing.value, id]);
  failed.value = without(failed.value, id);
  try {
    const chat = await continueAsChat(id);
    void loadChats();
    open(chatPath(chat.id));
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) void reloadSession();
    failed.value = new Set([...failed.value, id]);
  } finally {
    continuing.value = without(continuing.value, id);
  }
}
