// Files dropped or attached: each goes to a chat (`POST /api/chats/{id}/files`), which keeps it on the chat's bench
// (making one when the chat had none) as a turn of its own, drawn under that turn once the chat is read back. On a chat
// they go to that chat; anywhere else one drop starts one new chat. The person's words typed beside them go in the chat
// as a message, with any paste held beside them. A file kept leaves the sender's tray (`her/tray.ts`); one refused stays
// in it with why, and goes with the chat it was refused from.
import { signal } from '@preact/signals';
import { ApiError } from '../../api/client';
import { deleteChat, dropFile, sendInChat } from '../../api/chats';
import { attachedOn, pastedOn, unattachedOn } from '../her/attached';
import { wordsFor } from '../her/desk/drops';
import { makeChatIn, rereadProject } from '../project/projects';
import { movedTo, refusedIn, retrying, takenOut } from '../her/tray';
import { sentOn, typedOn, unsentOn } from '../her/unsent';
import { whyNot } from '../workshop/pieces/why';
import { loadChats, makeChat } from './chats';
import { isShown, refresh, sayOnEntering, send, summary } from './openChat';

type Why = Parameters<typeof whyNot>[0];

const BY_STATUS: Record<number, Why> = { 410: 'closed', 413: 'too_large', 415: 'unsupported', 422: 'empty' };

/** How one file ended: null when it was kept, otherwise why not. */
async function one(chat: number, file: File): Promise<Why | null> {
  try {
    const got = await dropFile(chat, file);
    if (got.status === 200) return null;
    return 'refused' in got ? got.refused.reason : BY_STATUS[got.status] ?? 'failed';
  } catch (error) {
    return error instanceof ApiError ? 'failed' : 'unreachable';
  }
}

/** Where a drop got to: the thread of the page it was made on, and whether it is working, the empty chat it could not take
 * back, or what went wrong. `turned` is the thread of the page a further drop was turned away on while it was working. */
export const dropped = signal<{ from: string; working: boolean; left: number | null; said: string | null; turned?: string }>({ from: '', working: false, left: null, said: null });

const set = (from: string, working: boolean, left: number | null, said: string | null) => { dropped.value = { from, working, left, said }; };

/** Chat `chat`'s page was left, so its note goes; a drop still uploading keeps its place, to say how it ends. */
export function leftChat(chat: number): void {
  if (dropped.value.from === `chat:${chat}` && !dropped.value.working) set('', false, null, null);
}

const turnAway = (thread: string) => { dropped.value = { ...dropped.value, turned: thread }; };

/** Sends each of `files` to chat `chat`: whether any was kept, and each one that was not, by name, with why,
 * except those whose chip in the tray of `from` (the thread they came from) says it. */
async function put(from: string, chat: number, files: readonly File[]): Promise<{ kept: boolean; said: string | null }> {
  let kept = false;
  const refused: string[] = [];
  for (const file of files) {
    const why = await one(chat, file);
    if (why === null) {
      kept = true;
      takenOut(from, file);
    } else {
      if (!refusedIn(from, file, whyNot(why))) refused.push(`${file.name}: ${whyNot(why)}`);
    }
  }
  return { kept, said: refused.join(' ') || null };
}

/** Sends `text` in chat `chat`, whose page may have been left since; whether it went. */
async function sayIn(chat: number, text: string, pasted: string | null): Promise<boolean> {
  if (isShown(chat)) return (await send(text, pasted)) === null;
  try {
    await sendInChat(chat, { text, said_aloud: false, ...(pasted === null ? {} : { attachment: { title: null, text: pasted } }) });
    return true;
  } catch {
    return false;
  }
}

/** Puts `files` in the open chat, one call each, and sends the typed words in that chat, also when its page has been left
 * by then; `dropped` says how it went. */
export async function dropInChat(files: readonly File[]): Promise<void> {
  const chat = summary.value;
  if (!chat || files.length === 0) return;
  const thread = `chat:${chat.id}`;
  if (dropped.value.working) return turnAway(thread);
  const typed = unsentOn(thread);
  const pasted = attachedOn(thread);
  set(thread, true, null, null);
  retrying(thread, files);
  const { kept, said } = await put(thread, chat.id, files);
  if (isShown(chat.id)) await refresh();
  set(thread, false, null, said);
  if (!kept) return;
  sentOn(thread);
  unattachedOn(thread);
  if (await sayIn(chat.id, wordsFor(typed), pasted)) return;
  typedOn(thread, typed);
  if (pasted !== null) pastedOn(thread, pasted);
}

/** Deletes the chat a drop made when none of its files were kept, so a refused drop leaves nothing behind. */
async function takeBack(from: string, chat: number, why: string | null): Promise<void> {
  try {
    await deleteChat(chat);
    set(from, false, null, why === null ? null : `${why} No chat was started.`);
  } catch {
    set(from, false, chat, [why, 'The empty chat it made is still there.'].filter(Boolean).join(' '));
  }
}

/** Starts one chat for `files`, loose or in `project`, and leaves the words typed on `thread` for that chat's page to
 * send. Answers the chat to open; null when there is none, and `dropped` says what happened: what was refused of a chat
 * that was opened is that chat's note, anything else `thread`'s. */
export async function dropInNewChat(thread: string, files: readonly File[], project: number | null = null): Promise<number | null> {
  if (files.length === 0) return null;
  if (dropped.value.working) {
    turnAway(thread);
    return null;
  }
  const typed = unsentOn(thread);
  const pasted = attachedOn(thread);
  set(thread, true, null, null);
  retrying(thread, files);
  const chat = project === null ? await makeChat() : await makeChatIn(project);
  if (chat === null) {
    set(thread, false, null, "Couldn't start a chat for that. Nothing was sent.");
    return null;
  }
  const reread = () => (project === null ? void loadChats() : rereadProject(project));
  const { kept, said } = await put(thread, chat, files);
  if (!kept) {
    await takeBack(thread, chat, said);
    reread();
    return null;
  }
  if (project !== null) reread();
  set(said === null ? thread : `chat:${chat}`, false, null, said);
  movedTo(thread, `chat:${chat}`, files);
  sentOn(thread);
  unattachedOn(thread);
  sayOnEntering(chat, wordsFor(typed), pasted);
  return chat;
}
