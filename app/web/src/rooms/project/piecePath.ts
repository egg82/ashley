// Where a piece found on a bench opens: the page that draws it, with the anchor the shell scrolls to.
import { getBench } from '../../api/benches';
import { getChatConversations, getChats } from '../../api/chats';
import { getSaved } from '../../api/saved';
import { chatPath } from '../chat/chats';
import { PAGE } from '../chat/openChat';
import { projectPath } from './projects';
import { newestResults } from './results';

const LIMIT = 50;

/** The chat on bench `bench` whose first read draws `piece`, or null when none does. */
async function chatHolding(bench: number, piece: number): Promise<number | null> {
  const { chats } = await getChats(LIMIT, String(bench));
  const pages = await Promise.all(chats.map((c) => getChatConversations(c.id, PAGE, null)));
  const at = pages.findIndex((page) => page.talks.some((t) => t.turns.some((turn) => turn.piece_ids.includes(piece))));
  return chats[at]?.id ?? null;
}

/** The project's page at its Archive or Saved row for `piece`, else the chat that draws it, else the project's page, at the
 * piece's tile when it has one (an older version has none) and as it opens when a read fails. */
export async function piecePath(bench: number, piece: number): Promise<string> {
  const project = projectPath(bench);
  const at = `#piece-${piece}`;
  try {
    const [detail, saved] = await Promise.all([getBench(bench), getSaved(LIMIT, bench)]);
    if (detail.shelf.some((p) => p.id === piece) || saved.saved.some((s) => s.newest_id === piece)) return project + at;
    const chat = await chatHolding(bench, piece);
    if (chat !== null) return chatPath(chat) + at;
    return newestResults(detail.pieces).some((p) => p.id === piece) ? project + at : project;
  } catch {
    return project;
  }
}
