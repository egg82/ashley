// Files dropped (or attached) on a chat: each goes to the chat (`POST /api/chats/{id}/files`), which keeps it on the chat's
// bench (making one when the chat had none) as a turn of its own, drawn under that turn once the chat is read back. The
// person's words typed beside them go in the chat as a message, as they did for a bench.
import { ApiError } from '../../api/client';
import { dropFile } from '../../api/chats';
import { dropped } from '../her/desk/dropOnBench';
import { wordsFor } from '../her/desk/drops';
import { sentOn, typedOn, unsentOn } from '../her/unsent';
import { whyNot } from '../workshop/pieces/why';
import { refresh, send, summary } from './openChat';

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

/** Puts `files` in the open chat, one call each, and sends the typed words in the chat; `dropped` says how it went. */
export async function dropInChat(files: readonly File[]): Promise<void> {
  const chat = summary.value;
  if (!chat || dropped.value.working || files.length === 0) return;
  const thread = `chat:${chat.id}`;
  const typed = unsentOn(thread);
  dropped.value = { working: true, bench: null, said: null };
  const results: (Why | null)[] = [];
  for (const file of files) results.push(await one(chat.id, file));
  await refresh();
  const refused = results.find((r) => r !== null) ?? null;
  const why = refused === null ? null : whyNot(refused);
  if (!results.includes(null)) {
    dropped.value = { working: false, bench: null, said: why ?? 'None of it was kept.' };
    return;
  }
  dropped.value = { working: false, bench: null, said: why };
  sentOn(thread);
  if (await send(wordsFor(typed)) !== null) typedOn(thread, typed);
}
