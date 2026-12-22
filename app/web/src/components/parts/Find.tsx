// Find: one box. Typing asks the records route and lists what every source keeps, grouped by kind, at once and with no
// model call; a source that could not answer is named, never read as having nothing. Following a record opens it where
// it lives. Asking her in words is an ordinary turn, so the box only hands her the same words. `FindRecords` and
// `follow` are pure; `Find` holds the typing.
import type { ComponentChildren } from 'preact';
import { useEffect, useRef, useState } from 'preact/hooks';
import type { FindResults, FoundRecord, PastConversation } from '../../api/types';
import { FindBenches } from './FindBenches';
import { benchRows, day, dayOf, destinationOf, findView, showsBenches, toggled, type BenchRows, type Scope } from './findView';
import type { Destination, FindSource } from './sources';

/** The wait after the last keystroke before the box asks. */
const TYPED_MS = 250;

/** Opens `record` where it lives, or hands `inline` the destination for the part to show where it is. */
export function follow(record: FoundRecord, source: FindSource, inline: (record: FoundRecord, to: Destination) => void): void {
  const to = destinationOf(record);
  if (to.to === 'bench') source.openBench(to.bench, to.piece);
  else inline(record, to);
}

export function FindRecords({ results, onFollow }: { results: FindResults; onFollow: (record: FoundRecord) => void }) {
  const view = findView(results);
  return (
    <div class="k-find-results">
      {view.unreachable.map((line) => <p key={line} class="k-find-down" role="alert"><span class="unk">unknown</span> {line}</p>)}
      {view.empty && <p class="meta">Nothing she keeps matches.</p>}
      {view.groups.map((g) => (
        <section key={g.kind} aria-label={g.heading}>
          <h3 class="label">{g.heading}</h3>
          <ul class="k-find-list">
            {g.records.map((r) => (
              <li key={`${r.kind}:${r.ref}`}>
                <button class="k-find-record" type="button" onClick={() => onFollow(r)}>
                  <span class="k-find-title">{r.title}</span>
                  <span class="meta">{dayOf(r)}{!r.confirmed && <>{r.when || r.dated ? ' · ' : ''}not confirmed</>}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}

function Conversation({ source, id, turn }: { source: FindSource; id: number; turn: number }) {
  const [read, setRead] = useState<PastConversation | null | undefined>(undefined);
  const mark = useRef<HTMLParagraphElement>(null);
  useEffect(() => {
    let live = true;
    setRead(undefined);
    source.conversation(id).then((c) => live && setRead(c), () => live && setRead(null));
    return () => { live = false; };
  }, [source, id]);
  useEffect(() => mark.current?.scrollIntoView?.({ block: 'center' }), [read]);
  if (read === undefined) return <p class="meta">Reading…</p>;
  if (read === null) return <p class="k-find-down" role="alert"><span class="unk">unknown</span> Couldn't read that conversation.</p>;
  return (
    <div class="k-find-talk">
      {read.lines.map((t) => (
        <p key={t.id} ref={t.id === turn ? mark : undefined} class={t.id === turn ? 'k-find-turn here' : 'k-find-turn'}>
          <span class="meta">{t.author === 'ashley' ? 'Ashley' : t.speaker ?? 'Someone'} · {day(t.at, null)}</span>
          {t.text}
        </p>
      ))}
    </div>
  );
}

function Opened({ record, to, source, card, close }: {
  record: FoundRecord; to: Destination; source: FindSource; card: (ref: string) => ComponentChildren; close: () => void;
}) {
  return (
    <div class="k-find-open">
      <button class="btn sm ghost" type="button" onClick={close}>‹ Back to results</button>
      {to.to === 'person' && card(source.me())}
      {to.to === 'conversation' && <Conversation source={source} id={to.conversation} turn={to.turn} />}
      {to.to === 'nowhere' && (
        <div>
          <p class="k-find-title">{record.title}</p>
          <p class="meta">{dayOf(record)}{!record.confirmed && ' · not confirmed'}</p>
          <p class="meta">{to.why}</p>
        </div>
      )}
    </div>
  );
}

type Shown = { results: FindResults | null | undefined; opened: { record: FoundRecord; to: Destination } | null };

/** `scope` is where the box starts: the Workshop opens it on the benches. */
export function Find({ source, card, scope: start = null }: { source: FindSource; card: (ref: string) => ComponentChildren; scope?: Scope }) {
  const [q, setQ] = useState('');
  const [scope, setScope] = useState<Scope>(start);
  const [shown, setShown] = useState<Shown>({ results: undefined, opened: null });
  const asked = useRef(0);
  const [benches, setBenches] = useState<BenchRows | null | undefined>(undefined);
  const [failed, setFailed] = useState<number | null>(null);
  const readBenches = () => source.benches().then((b) => setBenches(benchRows(b.open, b.closed)), () => setBenches(null));
  const listing = showsBenches(scope, q);
  useEffect(() => { if (listing) void readBenches(); }, [listing, source]);
  const reopen = async (id: number) => {
    const ok = await source.reopen(id);
    setFailed(ok ? null : id);
    if (ok) void readBenches();
  };
  useEffect(() => {
    const words = q.trim();
    const mine = ++asked.current;
    if (!words) return setShown({ results: undefined, opened: null });
    const timer = setTimeout(() => {
      source.find(words).then(
        (results) => mine === asked.current && setShown({ results, opened: null }),
        () => mine === asked.current && setShown({ results: null, opened: null }),
      );
    }, TYPED_MS);
    return () => clearTimeout(timer);
  }, [q, source]);
  const words = q.trim();
  const { results, opened } = shown;
  return (
    <section class="k-find" aria-label="Find">
      <h2 class="label">Find</h2>
      <div class="k-find-box">
        <input type="search" value={q} placeholder="Find anything she keeps" aria-label="Find anything she keeps"
          onInput={(e) => setQ(e.currentTarget.value)} />
        {words && <button class="btn sm" type="button" onClick={() => source.ask(words)}>Ask her</button>}
      </div>
      {!opened && !words && (
        <button class="pchip k-find-chip" type="button" aria-pressed={scope === 'benches'} onClick={() => setScope(toggled(scope))}>Projects</button>
      )}
      {listing && !opened && <FindBenches benches={benches} failed={failed} onOpen={(id) => source.openBench(id, null)} onReopen={(id) => void reopen(id)} />}
      {words && results === null && <p class="k-find-down" role="alert"><span class="unk">unknown</span> Couldn't search just now.</p>}
      {words && results && !opened && (
        <FindRecords results={results} onFollow={(r) => follow(r, source, (record, to) => setShown({ results, opened: { record, to } }))} />
      )}
      {opened && <Opened {...opened} source={source} card={card} close={() => setShown({ results, opened: null })} />}
    </section>
  );
}
