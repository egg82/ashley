// The Settings page: a heading with her line over what needs a person, the areas on the left (each with its status) and the
// chosen area's room on the right. On a phone the areas are the first screen and an area opens over them, with a way back.
import type { ComponentChildren } from 'preact';
import { useLocation } from 'preact-iso';
import { useEffect, useState } from 'preact/hooks';
import { loadWork } from '../../session/work';
import { roomForPath } from '../rooms';
import { facts, loadFacts } from './facts';
import { type AreaId, areaStatus, herLine, needsYou } from './needs';

const AREAS: readonly { id: AreaId; room: string; label: string; path: string }[] = [
  { id: 'people', room: 'household', label: 'Household', path: '/settings/household' },
  { id: 'her', room: 'manner', label: 'Her', path: '/settings/her' },
  { id: 'devices', room: 'devices', label: 'Devices', path: '/settings/devices' },
  { id: 'connections', room: 'connections', label: 'Connections', path: '/settings/connections' },
  { id: 'usage', room: 'spend', label: 'Usage', path: '/settings/usage' },
  { id: 'needs', room: 'needs', label: 'Needs you', path: '/settings/needs' },
];

/** Set when a person picks an area, so the room that opens shows the area and not the list. */
let chosen = false;

function Areas({ current, onPick }: { current: string; onPick: () => void }) {
  const f = facts.value;
  return (
    <nav class="sf-areas" aria-label="Settings areas">
      {AREAS.map((a) => {
        const s = areaStatus(a.id, f);
        return (
          <a key={a.id} class="sf-area" href={a.path} aria-current={a.room === current ? 'page' : undefined} onClick={() => { chosen = true; onPick(); }}>
            <b>{a.label}</b>
            <span class={`sf-st ${s.tone}`}>{s.tone === 'unknown' ? <span class="unk">{s.text}</span> : s.text}</span>
          </a>
        );
      })}
    </nav>
  );
}

export function SetupFrame({ children }: { children: ComponentChildren }) {
  const { path, url } = useLocation();
  const [list, setList] = useState(() => !chosen && !url.includes('#'));
  useEffect(() => {
    chosen = false;
    void loadFacts();
    void loadWork();
  }, []);
  const line = herLine(needsYou(facts.value));
  return (
    <div class="sf" data-phone={list ? 'list' : 'area'}>
      <header class="sf-head">
        <h1>Settings</h1>
        <p class="meta">Rarely needed. Set up once, then leave it to her.</p>
        {line && <div class="sf-callout"><b>Ashley</b><p>{line}</p></div>}
      </header>
      <div class="sf-left"><Areas current={roomForPath(path).id} onPick={() => setList(false)} /></div>
      <div class="sf-mid">
        <button class="btn sm ghost sf-back" type="button" onClick={() => setList(true)}>‹ Settings</button>
        {children}
      </div>
    </div>
  );
}
