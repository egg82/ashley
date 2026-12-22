// The chat menu's two ways into a project, for a chat that is in none: "Move to project…" lists the open projects to file it
// into, and "Make it a project" names the chat's own bench as one.
import { useLocation } from 'preact-iso';
import { useState } from 'preact/hooks';
import { projectPath } from '../project/projects';
import { benches } from '../workshop/model/benches';
import { becomeProject, moveTo } from './joining';
import { summary } from './openChat';

type Mode = 'move' | 'make' | null;

function Pick({ done, say }: { done: () => void; say: (words: string | null) => void }) {
  const go = async (id: number) => {
    const words = await moveTo(id);
    say(words);
    if (words === null) done();
  };
  return (
    <div class="chat-file" role="group" aria-label="Move to a project">
      {benches.value.map((b) => <button key={b.id} class="btn sm ghost" type="button" onClick={() => void go(b.id)}>{b.title}</button>)}
    </div>
  );
}

function Name({ say }: { say: (words: string | null) => void }) {
  const { route } = useLocation();
  const [title, setTitle] = useState(summary.value?.title ?? '');
  const go = async () => {
    if (title.trim() === '') return;
    const got = await becomeProject(title.trim());
    if (typeof got === 'number') route(projectPath(got));
    else say(got);
  };
  return (
    <span class="chat-file" role="group" aria-label="Make it a project">
      <input type="text" value={title} maxLength={80} aria-label="Project name" onInput={(e) => setTitle(e.currentTarget.value)}
        onKeyDown={(e) => e.key === 'Enter' && void go()} />
      <button class="btn sm primary" type="button" disabled={title.trim() === ''} onClick={() => void go()}>Make project</button>
    </span>
  );
}

/** `done` shuts the menu once the chat has moved. */
export function Filing({ done }: { done: () => void }) {
  const [mode, setMode] = useState<Mode>(null);
  const [words, setWords] = useState<string | null>(null);
  const at = summary.value?.bench_id ?? null;
  if (at !== null && benches.value.some((b) => b.id === at)) return null;
  const open = (m: Mode) => {
    setWords(null);
    setMode(mode === m ? null : m);
  };
  return (
    <>
      {benches.value.length > 0 && <button class="btn sm ghost" type="button" aria-expanded={mode === 'move'} onClick={() => open('move')}>Move to project…</button>}
      {mode === 'move' && <Pick done={done} say={setWords} />}
      <button class="btn sm ghost" type="button" aria-expanded={mode === 'make'} onClick={() => open('make')}>Make it a project</button>
      {mode === 'make' && <Name say={setWords} />}
      {words && <p class="meta chat-file-said" role="alert">{words}</p>}
    </>
  );
}
