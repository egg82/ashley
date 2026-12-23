// The Settings page: a heading with the areas as tabs beside it, her line when something waits on a person, and the chosen
// area's room under them, the page scrolling as one. A tab shows a status only when something waits or could not be read.
// On a phone the areas are the first screen, each with its status, and an area opens in their place, with a way back.
import type { ComponentChildren } from 'preact';
import { useLocation } from 'preact-iso';
import { useEffect, useState } from 'preact/hooks';
import { loadWork } from '../../session/work';
import { roomForPath } from '../rooms';
import { facts, loadFacts } from './facts';
import { type AreaId, areaStatus, herLine, type Need, needsYou } from './needs';
import { chosen, forgetPick, pickArea } from './pick';

const AREAS: readonly { id: AreaId; room: string; label: string; path: string }[] = [
  { id: 'people', room: 'household', label: 'Household', path: '/settings/household' },
  { id: 'her', room: 'manner', label: 'Her', path: '/settings/her' },
  { id: 'devices', room: 'devices', label: 'Devices', path: '/settings/devices' },
  { id: 'connections', room: 'connections', label: 'Connections', path: '/settings/connections' },
  { id: 'usage', room: 'spend', label: 'Usage', path: '/settings/usage' },
  { id: 'needs', room: 'needs', label: 'Needs you', path: '/settings/needs' },
];

function Areas({ current, onPick }: { current: string; onPick: () => void }) {
  const f = facts.value;
  return (
    <nav class="sf-areas" aria-label="Settings areas">
      {AREAS.map((a) => {
        const s = areaStatus(a.id, f);
        return (
          <a key={a.id} class="sf-area" href={a.path} aria-current={a.room === current ? 'page' : undefined} onClick={() => { pickArea(); onPick(); }}>
            <b>{a.label}</b>
            <span class={`sf-st ${s.tone}`}>{s.tone === 'unknown' ? <span class="unk">{s.text}</span> : s.text}</span>
          </a>
        );
      })}
    </nav>
  );
}

/** Her line over what waits, with the way to where it is handled. */
function Callout({ rows, onPick }: { rows: readonly Need[]; onPick: () => void }) {
  const one = new Set(rows.map((r) => r.path)).size === 1 ? rows[0]! : null;
  return (
    <p class="sf-callout">
      <b>Ashley</b> <span>{herLine(rows)}</span>
      <a href={one ? one.path : '/settings/needs'} onClick={() => { pickArea(); onPick(); }}>{one ? one.act : 'Needs you'}</a>
    </p>
  );
}

export function SetupFrame({ children }: { children: ComponentChildren }) {
  const { path } = useLocation();
  const [list, setList] = useState(() => !chosen && !location.hash);
  useEffect(() => {
    forgetPick();
    void loadFacts();
    void loadWork();
  }, []);
  const rows = needsYou(facts.value);
  const room = roomForPath(path).id;
  return (
    <div class="sf" data-phone={list ? 'list' : 'area'}>
      <h1>Settings</h1>
      <Areas current={room} onPick={() => setList(false)} />
      {rows && rows.length > 0 && room !== 'needs' && <Callout rows={rows} onPick={() => setList(false)} />}
      <div class="sf-mid">
        <button class="btn sm ghost sf-back" type="button" onClick={() => setList(true)}>‹ Settings</button>
        {children}
      </div>
    </div>
  );
}
