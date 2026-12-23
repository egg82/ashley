// The sidebar's Projects: the person's open projects, each linking to its page with how many chats it holds; the one on show
// (its page, or one of its chats) opens to list those chats under it. A + asks for a title and opens a new project.
import { useLocation } from 'preact-iso';
import { useEffect, useRef, useState } from 'preact/hooks';
import { summary } from '../../rooms/chat/openChat';
import { chatPath } from '../../rooms/chat/chats';
import { openProject, projectChats, projectPath, watchProjectChats } from '../../rooms/project/projects';
import { benches } from '../../rooms/workshop/model/benches';
import { chatOf, projectOf } from '../rooms';
import { Icon } from './Icon';

/** The project on show: a project's page, or the page of a chat that works on one. */
function shown(path: string): number | null {
  const chat = chatOf(path);
  if (chat === null) return projectOf(path);
  const at = summary.value?.id === chat ? summary.value.bench_id : null;
  return at !== null && benches.value.some((b) => b.id === at) ? at : null;
}

function Opening({ done }: { done: () => void }) {
  const box = useRef<HTMLInputElement>(null);
  const [failed, setFailed] = useState(false);
  const { route } = useLocation();
  useEffect(() => box.current?.focus(), []);
  const go = async () => {
    const title = box.current?.value.trim() ?? '';
    if (title === '') return;
    const to = await openProject(title);
    setFailed(to === null);
    if (to !== null) {
      done();
      route(to);
    }
  };
  return (
    <div class="sb-new" role="group" aria-label="Open a project">
      <input ref={box} type="text" maxLength={80} placeholder="Name the project" aria-label="Project name"
        onKeyDown={(e) => {
          if (e.key === 'Enter') void go();
          if (e.key === 'Escape') done();
        }} />
      <button class="btn sm primary" type="button" onClick={() => void go()}>Open</button>
      {failed && <p class="meta sb-note" role="alert">Couldn't make a new project. Try again.</p>}
    </div>
  );
}

export function Projects() {
  const { path } = useLocation();
  const open = shown(path);
  const chat = chatOf(path);
  const [adding, setAdding] = useState(false);
  useEffect(() => (open === null ? undefined : watchProjectChats(open)), [open]);
  return (
    <section class="sb-projects" aria-label="Projects">
      <h2 class="sb-title sb-title-row">
        <a href="/workshop" aria-current={path === '/workshop' ? 'page' : undefined}>Projects</a>
        <button class="sb-plus" type="button" aria-label="New project" title="New project" aria-expanded={adding} onClick={() => setAdding(!adding)}><Icon name="plus" /></button>
      </h2>
      {adding && <Opening done={() => setAdding(false)} />}
      <ul class="sb-list">
        {benches.value.map((b) => (
          <li key={b.id}>
            <a class="sb-item sb-bench" href={projectPath(b.id)} aria-current={projectOf(path) === b.id ? 'page' : undefined}>
              <Icon name="folder" /><span>{b.title}</span><small class="sb-count">{b.chat_count}</small>
            </a>
            {open === b.id && (
              <ul class="sb-kids">
                {(projectChats.value.get(b.id) ?? []).map((c) => (
                  <li key={c.id}><a class="sb-item sb-kid" href={chatPath(c.id)} aria-current={chat === c.id ? 'page' : undefined}><span>{c.title}</span></a></li>
                ))}
              </ul>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
