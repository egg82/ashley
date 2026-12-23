// All chats, at `/chat`: every chat of the person's, newest activity first, those in projects too, a page at a time, and a
// way to start one. A chat is renamed and deleted in the chat itself.
import { useLocation } from 'preact-iso';
import { useEffect, useState } from 'preact/hooks';
import { listed, listState, moreState, nextPage, projectName, readAgain, showMore, watchAllChats } from './chatPages';
import { ChatRows } from './ChatRows';
import { startChat } from './chats';

function More() {
  if (nextPage.value === null) return null;
  const reading = moreState.value === 'reading';
  return (
    <div class="chats-more">
      {moreState.value === 'failed' && <p class="meta pj-note" role="alert">Couldn't read more chats. Try again.</p>}
      <button class="btn" type="button" disabled={reading} onClick={() => void showMore()}>{reading ? 'Reading…' : 'Show more'}</button>
    </div>
  );
}

function List() {
  if (listState.value === 'reading') return <p class="pj-none meta">Reading…</p>;
  if (listState.value === 'unreachable') {
    return (
      <div class="panel mem-down ws-down" role="alert">
        <div class="mem-down-says">
          <b>Can't reach Ashley right now.</b>
          <button class="btn" type="button" onClick={() => void readAgain()}>Try again</button>
        </div>
      </div>
    );
  }
  return (
    <>
      {listed.value.length
        ? <ChatRows rows={listed.value} project={projectName} />
        : <p class="pj-none meta">No chats yet. Start one with New chat.</p>}
      <More />
    </>
  );
}

export function AllChats() {
  const { route } = useLocation();
  const [failed, setFailed] = useState(false);
  useEffect(() => watchAllChats(), []);
  const start = async () => {
    const to = await startChat();
    setFailed(to === null);
    if (to !== null) route(to);
  };
  return (
    <div class="pj">
      <div class="pj-page">
        <header class="pj-head">
          <h1>All chats</h1>
          <span class="pj-acts"><button class="btn primary" type="button" onClick={() => void start()}>＋ New chat</button></span>
          {failed && <p class="meta pj-note" role="alert">Couldn't start a chat. Try again.</p>}
        </header>
        <List />
      </div>
    </div>
  );
}
