// Files dropped (or attached) on a chat that already has a bench: they go onto that bench, and the person's words go in the
// chat. A chat with no bench yet has none to put them on, so those drops take the stream's way (`desk/dropOnBench.ts`): a new
// bench opens for them. The drop's piece is not yet named in the chat message: `ChatMessage` has no `piece_id`.
import { uploadAll } from '../workshop/model/upload';
import { whyNot } from '../workshop/pieces/why';
import { dropped } from '../her/desk/dropOnBench';
import { wordsFor } from '../her/desk/drops';
import { sentOn, typedOn, unsentOn } from '../her/unsent';
import { send, summary } from './openChat';

/** Puts `files` on the open chat's bench and sends the typed words in the chat; `dropped` says how it went. */
export async function dropInChat(files: readonly File[]): Promise<void> {
  const chat = summary.value;
  if (!chat || chat.bench_id === null || dropped.value.working || files.length === 0) return;
  const thread = `chat:${chat.id}`;
  const typed = unsentOn(thread);
  dropped.value = { working: true, bench: null, said: null };
  const outcomes = await uploadAll(chat.bench_id, files);
  const refused = outcomes.find((o) => !o.ok);
  const why = refused && !refused.ok ? whyNot(refused.why) : null;
  if (!outcomes.some((o) => o.ok)) {
    dropped.value = { working: false, bench: null, said: why ?? 'None of it was kept.' };
    return;
  }
  dropped.value = { working: false, bench: null, said: why };
  sentOn(thread);
  if (await send(wordsFor(typed)) !== null) typedOn(thread, typed);
}
