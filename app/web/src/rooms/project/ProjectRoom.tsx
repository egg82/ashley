// A project, at `/project/<id>`: its title, its chats newest first (each with its last line, how many results it made and
// when it last moved) and a way to start one in it, what was saved in it, every result on it (`ProjectResults.tsx`),
// what was archived from it (with Restore), and how she works on it (its kinds of work and method, `workshop/bench/Method.tsx`). Files dropped on an open project, or chosen
// with Add a file, start a chat in it holding them. Its Log (`ProjectLog.tsx`) lists the latest changes. An open project is
// renamed in place at its title and closed from its menu; a closed one reopens here.
import { useLocation } from 'preact-iso';
import { useEffect, useMemo, useState } from 'preact/hooks';
import type { BenchDetail } from '../../api/types';
import { Icon } from '../../shell/frame/Icon';
import { MoreMenu } from '../../shell/frame/MoreMenu';
import { RenameTitle } from '../../shell/frame/RenameTitle';
import { SavedList } from '../../shell/frame/SavedPanel';
import { titleEdit } from '../../shell/frame/titleEdit';
import { projectOf } from '../../shell/rooms';
import { act } from '../chat/pieceActs';
import { Toast } from '../chat/Toast';
import { moment } from '../memory/facts';
import { watchKept, kept, read } from '../saved/saved';
import { Method } from '../workshop/bench/Method';
import { benchState, detail, enterBench, leaveBench, loadBench, refresh, type BenchLoad } from '../workshop/model/bench';
import { close, loadRules, reopen, rules } from '../workshop/model/benches';
import { KindIcon } from '../workshop/pieces/KindIcon';
import { ChatRows } from '../chat/ChatRows';
import { chatPath } from '../chat/chats';
import { ProjectLog } from './ProjectLog';
import { ProjectLarge, ProjectResults, useLarge } from './ProjectResults';
import { chatInstead, chatsRead, projectChats, renameProject, startChatIn, watchProjectChats } from './projects';
import { useProjectDrops } from './useProjectDrops';

function Chats({ id }: { id: number }) {
  const rows = projectChats.value.get(id) ?? [];
  if (!rows.length) return <p class="pj-none meta">{chatsRead.value.has(id) ? 'No chats here yet. Start one and she works on this project.' : 'Reading…'}</p>;
  return <ChatRows rows={rows} />;
}

function Archive({ bench }: { bench: BenchDetail }) {
  if (!bench.shelf.length) return <p class="pj-none meta">Nothing archived.</p>;
  const closed = bench.bench.closed_at !== null;
  return (
    <ul class="pj-chats">
      {bench.shelf.map((p) => {
        const kind = rules.value?.kinds.find((k) => k.name === p.kind);
        return (
          <li class="pj-chat" key={p.id} id={`piece-${p.id}`}>
            <span class="pj-chat-ico" aria-hidden="true"><KindIcon kind={kind} /></span>
            <span class="pj-chat-text">
              <span class="pj-archived-title">{p.title}</span>
              <small class="meta">{`${kind?.label ?? p.kind} · ${p.changed_author === 'ashley' ? 'Ashley' : 'You'} · ${moment(p.changed_at)}`}</small>
            </span>
            {!closed && (
              <button class="btn sm" type="button" aria-label={`Restore ${p.title}`}
                onClick={() => void act(bench.bench.id, { type: 'restore', piece_id: p.id }, `Restored ${p.title}`, refresh)}>Restore</button>
            )}
          </li>
        );
      })}
    </ul>
  );
}

function Reopen({ id }: { id: number }) {
  const [failed, setFailed] = useState(false);
  const go = async () => {
    if (await reopen(id)) await refresh();
    else setFailed(true);
  };
  return (
    <>
      {failed && <span class="meta" role="alert">Couldn't reopen the project. Try again.</span>}
      <button class="btn sm primary" type="button" onClick={() => void go()}>Reopen</button>
    </>
  );
}

function Menu({ id, rename }: { id: number; rename: () => void }) {
  const { route } = useLocation();
  const [asking, setAsking] = useState(false);
  const [failed, setFailed] = useState(false);
  const confirm = async () => {
    if (await close(id)) route('/workshop');
    else setFailed(true);
  };
  return (
    <MoreMenu label="More for this project">
      {(shut) => (
        <>
          <button class="btn sm ghost" type="button" onClick={() => { rename(); shut(); }}>Rename</button>
          {!asking && <button class="btn sm ghost" type="button" onClick={() => setAsking(true)}>Close the project</button>}
          {asking && (
            <span class="chat-ask" role="group" aria-label="Close this project">
              <span class="meta">{failed ? "Couldn't close the project. Try again." : "It's kept, but leaves your projects."}</span>
              <button class="btn sm" type="button" onClick={() => void confirm()}>Close it</button>
              <button class="btn sm ghost" type="button" onClick={() => setAsking(false)}>Keep it open</button>
            </span>
          )}
        </>
      )}
    </MoreMenu>
  );
}

/** A project with nothing to show because its read ended: one still being read is `Reading`, and does not type here. */
function Down({ why }: { why: Exclude<BenchLoad, 'loading' | 'ready'> }) {
  const missing = why === 'missing';
  return (
    <div class="panel mem-down ws-down" role={missing ? undefined : 'alert'}>
      <div class="mem-down-says">
        <b>{missing ? 'No project of yours here.' : "This project didn't load."}</b>
        {missing ? <a class="btn" href="/workshop">Your projects</a> : <button class="btn" type="button" onClick={() => void loadBench()}>Try again</button>}
      </div>
    </div>
  );
}

/** Takes a loose chat's bench to its chat, in place of this page in the history; whether the page is still to be held back. */
function useOwnChat(id: number, unlisted: boolean): boolean {
  const { route } = useLocation();
  const [stays, setStays] = useState(false);
  useEffect(() => {
    if (!unlisted) return;
    let live = true;
    void chatInstead(id, location.hash).then((to) => {
      if (!live) return;
      if (to === null) setStays(true);
      else route(to, true);
    });
    return () => { live = false; };
  }, [id, unlisted]);
  return unlisted && !stays;
}

function Reading() {
  return <div class="pj"><p class="pj-none meta">Reading…</p></div>;
}

function Page({ id }: { id: number }) {
  const { route } = useLocation();
  const [failed, setFailed] = useState(false);
  const edit = useMemo(() => titleEdit(renameProject), []);
  const bench = detail.value?.bench.id === id ? detail.value : null;
  useEffect(() => watchProjectChats(id), [id]);
  useEffect(() => watchKept(id), [id]);
  const leaving = useOwnChat(id, bench?.bench.bench_listed === false);
  const closed = bench !== null && bench.bench.closed_at !== null;
  const drops = useProjectDrops(id, closed);
  const large = useLarge();
  if (leaving) return <Reading />;
  if (!bench) {
    const state = benchState.value;
    // `ready` here is the project shown before this one: this one's read has not started
    return state === 'loading' || state === 'ready' ? <Reading /> : <div class="pj"><Down why={state} /></div>;
  }
  const start = async () => {
    const to = await startChatIn(id);
    setFailed(to === null);
    if (to !== null) route(to);
  };
  return (
    <>
    <div class={drops.over ? 'pj dropping' : 'pj'} {...drops.handlers}>
      <div class="pj-page">
        <header class="pj-head">
          {closed ? <h1>{bench.bench.title}</h1> : <RenameTitle edit={edit} title={bench.bench.title} kind="pj-title" label="Project title" max={rules.value?.title_max_chars} />}
          <span class="pj-acts">
            {!closed && <button class="btn primary" type="button" onClick={() => void start()}>＋ New chat in this project</button>}
            {drops.add}
            <ProjectLog bench={bench} />
            {closed ? <Reopen id={id} /> : <Menu id={id} rename={edit.start} />}
          </span>
          {failed && <p class="meta pj-note" role="alert">Couldn't start a chat. Try again.</p>}
          {drops.why && <p class="meta pj-note" role="alert">{drops.why}</p>}
        </header>
        <div class="pj-grid">
          <section aria-labelledby="pj-chats-h">
            <h2 id="pj-chats-h">Chats</h2>
            <Chats id={id} />
          </section>
          <section aria-labelledby="pj-saved-h">
            <h2 id="pj-saved-h">Saved</h2>
            {kept.value.length
              ? <SavedList rows={kept.value} here={false} off={() => undefined} anchored />
              : <p class="pj-none meta">{read.value ? 'Save a result in one of its chats to keep its latest version here.' : 'Reading…'}</p>}
          </section>
        </div>
        <section class="pj-made" aria-labelledby="pj-made-h">
          <h2 id="pj-made-h">Results</h2>
          <ProjectResults bench={bench} open={large.open} />
        </section>
        <div class="pj-grid">
          <section aria-labelledby="pj-method-h">
            <h2 id="pj-method-h">How she works on this</h2>
            <Method bench={bench} rules={rules.value} />
          </section>
          <section aria-labelledby="pj-archive-h">
            <h2 id="pj-archive-h">Archive</h2>
            <Archive bench={bench} />
          </section>
        </div>
      </div>
    </div>
    <ProjectLarge bench={bench} at={large.at} from={large.from} open={large.open} close={large.close} />
    </>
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
  return (
    <>
      {id === null ? <div class="pj"><Down why="missing" /></div> : <Page key={id} id={id} />}
      <Toast />
    </>
  );
}
