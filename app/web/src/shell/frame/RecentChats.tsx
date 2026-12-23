// The sidebar's "Recent chats": the person's newest loose chats, each linking to its page, and a + that starts a new one and
// opens it, and "All chats" under them. The list is read and kept current by the sidebar (`rooms/chat/chats.ts`).
import { useLocation } from 'preact-iso';
import { useState } from 'preact/hooks';
import { chatPath, chats, startChat } from '../../rooms/chat/chats';
import { chatOf, isChatList } from '../rooms';
import { Icon } from './Icon';

/** How many of the chats the sidebar lists. */
const SHOWN = 8;

export function RecentChats() {
  const { path, route } = useLocation();
  const open = chatOf(path);
  const [failed, setFailed] = useState(false);
  const start = async () => {
    const to = await startChat();
    setFailed(to === null);
    if (to !== null) route(to);
  };
  return (
    <section class="sb-recent" aria-label="Recent chats">
      <h2 class="sb-title sb-title-row">
        Recent chats
        <button class="sb-plus" type="button" aria-label="New chat" title="New chat" onClick={() => void start()}><Icon name="plus" /></button>
      </h2>
      {failed && <p class="meta sb-note" role="alert">Couldn't start a chat. Try again.</p>}
      <ul class="sb-list">
        {chats.value.slice(0, SHOWN).map((c) => (
          <li key={c.id}><a class="sb-item sb-chat" href={chatPath(c.id)} aria-current={open === c.id ? 'page' : undefined}><span>{c.title}</span></a></li>
        ))}
      </ul>
      <a class="sb-item sb-all" href="/chat" aria-current={isChatList(path) ? 'page' : undefined}>All chats →</a>
    </section>
  );
}
