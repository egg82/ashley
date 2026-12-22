// The chat's title, renamed in place (Enter or leaving the box saves, Esc puts it back), and its menu: Rename, Move to project and Make it a project (for a chat in none), and Delete. A
// deleted chat leaves the lists and the person lands on Home; its conversations are kept.
import { useLocation } from 'preact-iso';
import { useEffect, useRef, useState } from 'preact/hooks';
import { sheet } from '../saved/saved';
import { Filing } from './Filing';
import { remove, rename, summary } from './openChat';

function Title({ title, editing, start, done }: { title: string; editing: boolean; start: () => void; done: () => void }) {
  const box = useRef<HTMLInputElement>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => { if (editing) box.current?.select(); }, [editing]);
  if (!editing) return <h1 class="chat-title"><button type="button" title="Rename" onClick={start}>{title}</button></h1>;
  const save = async () => {
    const next = box.current?.value.trim() ?? '';
    if (next === '' || next === title) return done();
    if (await rename(next)) done();
    else setFailed(true);
  };
  return (
    <>
      <input ref={box} class="chat-title edit" aria-label="Chat title" defaultValue={title} maxLength={120}
        onKeyDown={(e) => {
          if (e.key === 'Enter') void save();
          if (e.key === 'Escape') done();
        }}
        onBlur={() => void save()} />
      {failed && <span class="meta" role="alert">Didn't rename. Try again.</span>}
    </>
  );
}

function Menu({ rename: start }: { rename: () => void }) {
  const menu = useRef<HTMLDetailsElement>(null);
  const [asking, setAsking] = useState(false);
  const [failed, setFailed] = useState(false);
  const { route } = useLocation();
  useEffect(() => {
    const away = (e: Event) => {
      const el = menu.current;
      if (el?.open && !(e.target instanceof Node && el.contains(e.target))) el.open = false;
    };
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && menu.current && (menu.current.open = false);
    document.addEventListener('pointerdown', away);
    document.addEventListener('keydown', esc);
    return () => {
      document.removeEventListener('pointerdown', away);
      document.removeEventListener('keydown', esc);
    };
  }, []);
  const gone = async () => {
    if (await remove()) route('/');
    else setFailed(true);
  };
  return (
    <details class="chat-menu" ref={menu}>
      <summary class="btn sm ghost" aria-label="More for this chat" title="More for this chat">⋯</summary>
      <div class="chat-pop">
        <a class="btn sm ghost" href={`/chat/${summary.value?.id ?? 0}/bench`}>Bench view</a>
        <button class="btn sm ghost chat-saved-item" type="button" onClick={() => { sheet.value = true; if (menu.current) menu.current.open = false; }}>Saved</button>
        <button class="btn sm ghost" type="button" onClick={() => { start(); if (menu.current) menu.current.open = false; }}>Rename</button>
        <Filing done={() => { if (menu.current) menu.current.open = false; }} />
        {!asking && <button class="btn sm ghost" type="button" onClick={() => setAsking(true)}>Delete</button>}
        {asking && (
          <span class="chat-ask" role="group" aria-label="Delete this chat">
            <span class="meta">{failed ? "Didn't delete. Try again." : 'It leaves your chats.'}</span>
            <button class="btn sm" type="button" onClick={() => void gone()}>Delete it</button>
            <button class="btn sm ghost" type="button" onClick={() => setAsking(false)}>Keep it</button>
          </span>
        )}
      </div>
    </details>
  );
}

export function ChatHead() {
  const [editing, setEditing] = useState(false);
  const title = summary.value?.title;
  if (title === undefined) return null;
  return (
    <header class="chat-head">
      <Title title={title} editing={editing} start={() => setEditing(true)} done={() => setEditing(false)} />
      <Menu rename={() => setEditing(true)} />
    </header>
  );
}
