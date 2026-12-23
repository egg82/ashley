// The chat's title, renamed in place (Enter or leaving the box saves, Esc puts it back), and its menu: Rename, Move to project and Make it a project (for a chat in none), and Delete. A
// deleted chat leaves the lists and the person lands on All chats; its conversations are kept.
import { useLocation } from 'preact-iso';
import { useMemo, useState } from 'preact/hooks';
import { MoreMenu } from '../../shell/frame/MoreMenu';
import { RenameTitle } from '../../shell/frame/RenameTitle';
import { titleEdit } from '../../shell/frame/titleEdit';
import { sheet } from '../saved/saved';
import { Filing } from './Filing';
import { remove, rename, summary } from './openChat';

function Menu({ rename: start }: { rename: () => void }) {
  const [asking, setAsking] = useState(false);
  const [failed, setFailed] = useState(false);
  const { route } = useLocation();
  const gone = async () => {
    if (await remove()) route('/chat');
    else setFailed(true);
  };
  return (
    <MoreMenu label="More for this chat">
      {(shut) => (
        <>
          <a class="btn sm ghost" href={`/chat/${summary.value?.id ?? 0}/bench`}>Bench view</a>
          <button class="btn sm ghost chat-saved-item" type="button" onClick={() => { sheet.value = true; shut(); }}>Saved</button>
          <button class="btn sm ghost" type="button" onClick={() => { start(); shut(); }}>Rename</button>
          <Filing done={shut} />
          {!asking && <button class="btn sm ghost" type="button" onClick={() => setAsking(true)}>Delete</button>}
          {asking && (
            <span class="chat-ask" role="group" aria-label="Delete this chat">
              <span class="meta">{failed ? "Couldn't delete the chat. Try again." : 'It leaves your chats.'}</span>
              <button class="btn sm" type="button" onClick={() => void gone()}>Delete it</button>
              <button class="btn sm ghost" type="button" onClick={() => setAsking(false)}>Keep it</button>
            </span>
          )}
        </>
      )}
    </MoreMenu>
  );
}

export function ChatHead() {
  const edit = useMemo(() => titleEdit(rename), []);
  const title = summary.value?.title;
  if (title === undefined) return null;
  return (
    <header class="chat-head">
      <RenameTitle edit={edit} title={title} kind="chat-title" label="Chat title" max={120} />
      <Menu rename={edit.start} />
    </header>
  );
}
