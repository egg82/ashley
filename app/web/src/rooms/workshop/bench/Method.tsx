// A bench's kinds of work as chips, which she sets and the person may add to or take off, and the method (skill) of the
// kind on show: its text, how often it was edited, the changelog with a rollback to any live version, the pin that makes her edits wait for
// approval, and her edit waiting when it does.
import { useEffect, useState } from 'preact/hooks';
import type { BenchDetail, SkillDetail, SkillVersion, WorkshopKinds } from '../../../api/types';
import { day } from '../../memory/facts';
import { added, offered, removed } from '../model/kinds';
import { change, loadSkill, setWork, skill, slugOf, trouble } from '../model/method';

function who(v: SkillVersion): string {
  return v.author === 'ashley' ? 'hers' : 'yours';
}

function Waiting({ kind, v, body }: { kind: string; v: SkillVersion; body: string | null }) {
  return (
    <div class="ws-m-wait" role="group" aria-label="Her edit waiting">
      <b>Her edit waits for you</b>
      <span class="meta">{v.what} — {v.why}</span>
      {body && <pre class="ws-m-text">{body}</pre>}
      <span class="ws-acts">
        <button class="btn sm primary" type="button" onClick={() => void change(kind, { version: v.skill_version, approve: true })}>Approve</button>
        <button class="btn sm" type="button" onClick={() => void change(kind, { version: v.skill_version, approve: false })}>Decline</button>
      </span>
    </div>
  );
}

function Log({ s }: { s: SkillDetail }) {
  if (s.changelog.length === 0) return <p class="meta">No edits yet. Every edit lands here with what and why.</p>;
  return (
    <ol class="ws-m-log">
      {s.changelog.map((v) => (
        <li key={v.skill_version} data-status={v.status}>
          <span class="ws-m-v">v{v.skill_version}</span>
          <span class="ws-m-what">{v.what}<span class="meta"> — {v.why} · {who(v)} · {day(v.at)}{v.status !== 'live' ? ` · ${v.status === 'proposed' ? 'waiting' : 'declined'}` : ''}</span></span>
          {v.status === 'live' && v.skill_version !== s.skill_version && (
            <button class="btn sm ghost" type="button" onClick={() => void change(s.kind, { rollbackTo: v.skill_version })}>Roll back to this</button>
          )}
        </li>
      ))}
    </ol>
  );
}

function Panel({ s }: { s: SkillDetail }) {
  return (
    <div class="ws-m-panel">
      <label class="ws-m-pin">
        <input type="checkbox" checked={s.pinned} onChange={(e) => void change(s.kind, { pin: e.currentTarget.checked })} />
        Hold her edits for my approval
      </label>
      {s.waiting && <Waiting kind={s.kind} v={s.waiting} body={s.waiting_body} />}
      <pre class="ws-m-text">{s.body}</pre>
      <Log s={s} />
    </div>
  );
}

const NEW = '\u0000new';

function Start({ id, work, done }: { id: number; work: string[]; done: () => void }) {
  const [label, setLabel] = useState('');
  const slug = slugOf(label);
  const go = async () => {
    if (await setWork(id, [...work, slug], label.trim())) done();
  };
  return (
    <span class="ws-ask" role="group" aria-label="Start a kind of work">
      <input type="text" value={label} maxLength={60} placeholder="What to call it" aria-label="Name of the kind of work"
             onInput={(e) => setLabel(e.currentTarget.value)} onKeyDown={(e) => e.key === 'Enter' && slug && void go()} />
      <button class="btn sm primary" type="button" disabled={!slug} onClick={() => void go()}>Start it</button>
      <button class="btn sm ghost" type="button" onClick={done}>Never mind</button>
    </span>
  );
}

interface Props {
  bench: BenchDetail;
  rules: WorkshopKinds | null;
}

export function Method({ bench, rules }: Props) {
  const b = bench.bench;
  const [open, setOpen] = useState(false);
  const [starting, setStarting] = useState(false);
  const [picked, setPicked] = useState<string | null>(null);
  const kinds = rules?.work_kinds ?? [];
  const cap = rules?.max_work_kinds ?? 1;
  const shown = picked !== null && b.work.includes(picked) ? picked : (b.work[0] ?? null);
  useEffect(() => void loadSkill(shown), [shown, bench]);
  const s = skill.value;
  const here = s && s.kind === shown ? s : null;
  const closed = b.closed_at !== null;
  const label = (name: string) => kinds.find((k) => k.name === name)?.label ?? name;
  const next = (name: string) => added(b.work, name, cap);
  return (
    <div class="ws-method">
      <span class="ws-m-kind">
        <span class="meta">Kinds of work</span>
        {b.work.length === 0 && <span class="meta">Not set yet</span>}
        {b.work.map((name) => (
          <span key={name} class="ws-m-chip" data-on={name === shown}>
            <button class="ws-m-pick" type="button" aria-pressed={name === shown} onClick={() => setPicked(name)}>{label(name)}</button>
            {!closed && (
              <button class="ws-m-x" type="button" aria-label={`Take off ${label(name)}`} onClick={() => void setWork(b.id, removed(b.work, name))}>×</button>
            )}
          </span>
        ))}
        {!closed && b.work.length < cap && (
          <select aria-label="Add a kind of work" value=""
                  onChange={(e) => {
                    const v = e.currentTarget.value;
                    if (v === NEW) setStarting(true);
                    else if (v && next(v)) void setWork(b.id, next(v) ?? []);
                  }}>
            <option value="">Add a kind…</option>
            {offered(kinds, b.work).map((k) => <option key={k.name} value={k.name}>{k.label}</option>)}
            <option value={NEW}>Another kind…</option>
          </select>
        )}
      </span>
      {starting && <Start id={b.id} work={b.work} done={() => setStarting(false)} />}
      {shown && (
        <span class="ws-m-sum">
          {here ? <>Method v{here.skill_version} · {here.edits === 1 ? '1 edit' : `${here.edits} edits`}{here.pinned ? ' · held for you' : ''}{here.seeded_from ? ` · from ${here.seeded_from}` : ''}</>
            : <span class="meta">No method written for this yet. She writes one as she learns what works.</span>}
          {here?.waiting && <span class="pill">her edit waits</span>}
        </span>
      )}
      {here && <button class="btn sm ghost" type="button" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'Hide method' : 'Read method'}</button>}
      {trouble.value && <span class="meta" role="alert">{trouble.value}</span>}
      {here && open && <Panel s={here} />}
    </div>
  );
}
