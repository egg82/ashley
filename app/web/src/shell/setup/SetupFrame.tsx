// The Set up rooms in one frame: each area with its status on the left (so there is no Set up home page), the room as it
// is in the middle, and on the right her line over what needs a person. On a phone the left column is the first screen
// and an area opens over it, with a way back.
import type { ComponentChildren } from 'preact';
import { useLocation } from 'preact-iso';
import { useEffect, useState } from 'preact/hooks';
import { person } from '../../session/session';
import { loadWork } from '../../session/work';
import { CATALOGUE_PATH, roomForPath, YOU } from '../rooms';
import { facts, loadFacts } from './facts';
import { type AreaId, areaStatus, herLine, type Need, needsYou } from './needs';

const AREAS: readonly { id: AreaId; label: string; path: string }[] = [
  { id: 'devices', label: 'Devices', path: '/settings/devices' },
  { id: 'people', label: 'Household', path: '/settings/household' },
  { id: 'connections', label: 'Connections', path: '/settings/connections' },
];

const AREA_OF: Record<string, AreaId | undefined> = { devices: 'devices', household: 'people', connections: 'connections' };

/** Set when a person picks an area, so the room that opens shows the area and not the list. */
let chosen = false;

function Areas({ current, onPick }: { current: AreaId | undefined; onPick: () => void }) {
  const f = facts.value;
  const admin = Boolean(person.value?.admin);
  return (
    <nav class="sf-areas" aria-label="Set up">
      <h2 class="label">Set up</h2>
      {AREAS.map((a) => {
        const s = areaStatus(a.id, f);
        return (
          <a key={a.id} class="sf-area" href={a.path} aria-current={a.id === current ? 'page' : undefined} onClick={() => { chosen = true; onPick(); }}>
            <b>{a.label}</b>
            <span class={`sf-st ${s.tone}`}>{s.tone === 'unknown' ? <span class="unk">{s.text}</span> : s.text}</span>
          </a>
        );
      })}
      <h2 class="label">You · {person.value?.name}</h2>
      <a class="sf-area" href={`${YOU[0]!.path}#${YOU[0]!.anchor}`} onClick={() => { chosen = true; onPick(); }}>
        <b>Trust and quiet</b>
        <span class="sf-st quiet">quiet hours, what she may just do</span>
      </a>
      <p class="meta sf-also">
        Also under Set up, as they are: <a href="/settings/usage">Usage</a>{admin && <>, <a href={CATALOGUE_PATH}>Model catalogue</a></>}.
      </p>
    </nav>
  );
}

function NeedRow({ n }: { n: Need }) {
  return (
    <li class="b-row">
      <div class="b-top">
        <div class="b-t">
          <span class="b-title">{n.title}</span>
          <div class="meta b-sub">{n.sub}</div>
        </div>
        <div class="b-acts"><a class="btn sm ghost" href={n.path}>{n.act}</a></div>
      </div>
    </li>
  );
}

function Needs() {
  const rows = needsYou(facts.value);
  const line = herLine(rows);
  return (
    <aside class="sf-needs" aria-label="What needs you">
      <h2 class="label sf-her">Ashley</h2>
      {line ? <p class="sf-line">{line}</p> : <p class="meta">{person.value?.admin ? <span class="unk">not read</span> : 'Only an admin can see what is waiting here.'}</p>}
      {rows && rows.length > 0 && (
        <section class="b-lane" data-lane="waiting" aria-label="Needs you">
          <h2 class="label b-lh">Needs you <span class="b-count">· {rows.length}</span></h2>
          <ul class="b-rows">{rows.map((n) => <NeedRow key={n.key} n={n} />)}</ul>
        </section>
      )}
      <p class="meta sf-foot">Last heard isn't recorded for any device yet, so none here claims to be online.</p>
    </aside>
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
  const current = AREA_OF[roomForPath(path).id];
  return (
    <div class="sf" data-phone={list ? 'list' : 'area'}>
      <div class="sf-left">
        <Needs />
        <Areas current={current} onPick={() => setList(false)} />
      </div>
      <div class="sf-mid">
        <button class="btn sm ghost sf-back" type="button" onClick={() => setList(true)}>‹ Set up</button>
        {children}
      </div>
      <div class="sf-right"><Needs /></div>
    </div>
  );
}
