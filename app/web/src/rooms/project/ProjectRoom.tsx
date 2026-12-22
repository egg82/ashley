// A project, at `/project/<id>`: its title, its chats newest first (each with when it last moved) and a way to start one in
// it, what was saved in it, and how she works on it (its kinds of work and method, `workshop/bench/Method.tsx`). A closed
// project reopens here. Its bench's canvas is still at `/workshop/<id>`.
import { useLocation } from 'preact-iso';
import { useEffect, useState } from 'preact/hooks';
import { Icon } from '../../shell/frame/Icon';
import { SavedList } from '../../shell/frame/SavedPanel';
import { projectOf } from '../../shell/rooms';
import { when } from '../her/where';
import { watchKept, kept, read } from '../saved/saved';
import { Method } from '../workshop/bench/Method';
import { benchState, detail, enterBench, leaveBench, loadBench, refresh } from '../workshop/model/bench';
import { close, loadRules, reopen, rules } from '../workshop/model/benches';
import { chatPath } from '../chat/chats';
import { chatsRead, projectChats, startChatIn, watchProjectChats } from './projects';

function Chats({ id }: { id: number }) {
  const rows = projectChats.value.get(id) ?? [];
  if (!rows.length) return <p class="pj-none meta">{chatsRead.value.has(id) ? 'No chats here yet. Start one and she works on this project.' : 'Reading…'}</p>;
  return (
    <ul class="pj-chats">
      {rows.map((c) => (
        <li key={c.id}>
          <a class="pj-chat" href={chatPath(c.id)}>
            <span class="pj-chat-ico"><Icon name="chat" /></span>
            <span class="pj-chat-text"><b>{c.title}</b><small class="meta">{when(c.last_active_at)}</small></span>
            <span class="pj-go" aria-hidden="true">→</span>
          </a>
        </li>
      ))}
    </ul>
  );
}

function Shutting({ id, closed }: { id: number; closed: boolean }) {
  const { route } = useLocation();
  const [asking, setAsking] = useState(false);
  const [failed, setFailed] = useState(false);
  if (closed) {
    const go = async () => {
      if (await reopen(id)) await refresh();
      else setFailed(true);
    };
    return (
      <>
        {failed && <span class="meta" role="alert">Didn't reopen. Try again.</span>}
        <button class="btn sm primary" type="button" onClick={() => void go()}>Reopen</button>
      </>
    );
  }
  if (!asking) return <button class="btn sm ghost" type="button" onClick={() => setAsking(true)}>Close the project</button>;
  const confirm = async () => {
    if (await close(id)) route('/workshop');
    else setFailed(true);
  };
  return (
    <span class="ws-ask" role="group" aria-label="Close this project">
      <span class="meta">{failed ? "Didn't close. Try again." : "It's kept, but leaves your projects."}</span>
      <button class="btn sm" type="button" onClick={() => void confirm()}>Close it</button>
      <button class="btn sm ghost" type="button" onClick={() => setAsking(false)}>Keep it open</button>
    </span>
  );
}

function Down({ missing }: { missing: boolean }) {
  return (
    <div class="panel mem-down ws-down" role={missing ? undefined : 'alert'}>
      <div class="mem-down-says">
        <b>{missing ? 'No project of yours here.' : "This project didn't load."}</b>
        {missing ? <a class="btn" href="/workshop">Your projects</a> : <button class="btn" type="button" onClick={() => void loadBench()}>Try again</button>}
      </div>
    </div>
  );
}

function Page({ id }: { id: number }) {
  const { route } = useLocation();
  const [failed, setFailed] = useState(false);
  const bench = detail.value?.bench.id === id ? detail.value : null;
  useEffect(() => watchProjectChats(id), [id]);
  useEffect(() => watchKept(id), [id]);
  if (!bench) return <Down missing={benchState.value === 'missing'} />;
  const closed = bench.bench.closed_at !== null;
  const start = async () => {
    const to = await startChatIn(id);
    setFailed(to === null);
    if (to !== null) route(to);
  };
  return (
    <div class="pj-page">
      <header class="pj-head">
        <h1>{bench.bench.title}</h1>
        <span class="pj-acts">
          {!closed && <button class="btn primary" type="button" onClick={() => void start()}>＋ New chat in this project</button>}
          <Shutting id={id} closed={closed} />
        </span>
        {failed && <p class="meta pj-note" role="alert">Didn't start a chat. Try again.</p>}
      </header>
      <div class="pj-grid">
        <section aria-labelledby="pj-chats-h">
          <h2 id="pj-chats-h">Chats</h2>
          <Chats id={id} />
          <h2 class="pj-method-h">How she works on this</h2>
          <Method bench={bench} rules={rules.value} />
        </section>
        <section aria-labelledby="pj-saved-h">
          <h2 id="pj-saved-h">Saved</h2>
          {kept.value.length
            ? <SavedList rows={kept.value} here={false} off={() => undefined} />
            : <p class="pj-none meta">{read.value ? 'Save a result in one of its chats to keep its latest version here.' : 'Reading…'}</p>}
        </section>
      </div>
    </div>
  );
}

export function ProjectRoom() {
  const { path } = useLocation();
  const id = projectOf(path);
  useEffect(() => {
    if (id === null) return;
    enterBench(id);
    void loadRules();
    return leaveBench;
  }, [id]);
  return <div class="pj" key={id ?? 'none'}>{id === null ? <Down missing /> : <Page id={id} />}</div>;
}
