// The line under a conversation in her stream that continues it as a chat, or links to the chat it is (`continue.ts`).
import { useLocation } from 'preact-iso';
import { carryOn, continuing, failed, under, type Standing } from './continue';
import type { Line } from './overlay';

export function ContinueChat({ conversation, standing, lines, busy }: {
  conversation: number; standing: Standing; lines: readonly Pick<Line, 'author' | 'follows' | 'working'>[]; busy: boolean;
}) {
  const { route } = useLocation();
  const shows = under(standing, lines, busy);
  if (!shows) return null;
  const press = () => {
    const at = location.pathname;
    // A person who has left for another page meanwhile is not pulled to the chat.
    void carryOn(conversation, (path) => { if (location.pathname === at) route(path); });
  };
  return (
    <p class="chat-continue">
      {shows !== 'offer' ? <a class="linkish" href={shows.chat}>Open the chat</a> : (
        <>
          <button class="linkish" type="button" disabled={continuing.value.has(conversation)} onClick={press}>Continue as a chat</button>
          {failed.value.has(conversation) && <span class="meta" role="alert">Couldn't continue this as a chat. Try again.</span>}
        </>
      )}
    </p>
  );
}
