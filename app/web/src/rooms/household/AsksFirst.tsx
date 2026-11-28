// What she checks with a person about first when she acts on her own: a list of what asks first, each with a way to take it
// off, and a way to add more from what she just does. One list for a connection's card and for a person's own calls that
// go through none. A connection that keeps no kinds draws nothing.
import { useEffect, useState } from 'preact/hooks';
import type { TrustRow } from '../../api/types';
import { loadTrust, scopeOf, setTrust, type TrustSaid } from './trust';
import { addable, asking, lockedLine } from './trustChoices';

const SAID: Record<TrustSaid, string> = {
  saved: 'Saved.',
  failed: "That didn't go through. Nothing changed.",
  changed: 'These changed since you opened them. Showing the latest.',
  refused: "That isn't something these take. Nothing changed.",
  not_yours: "Only an admin, or the person who added this, can take one off. Nothing changed.",
};

function Asked({ row, busy, onRemove }: { row: TrustRow; busy: boolean; onRemove: () => void }) {
  const why = lockedLine(row);
  return (
    <li class="hh-trust-row">
      <span class="hh-trust-what">{row.label}</span>
      <button class="btn sm ghost" type="button" disabled={busy || why !== null} aria-label={`Stop asking first: ${row.label}`}
        onClick={onRemove}>Remove</button>
      {why && <span class="meta hh-trust-why">{why}</span>}
    </li>
  );
}

function Add({ rows, busy, add }: { rows: TrustRow[]; busy: boolean; add: (kind: string) => void }) {
  const [kind, setKind] = useState('');
  if (rows.length === 0) return null;
  return (
    <div class="hh-trust-add">
      <select aria-label="What she should ask first about" value={kind} onChange={(e) => setKind(e.currentTarget.value)}>
        <option value="">Ask first about…</option>
        {rows.map((r) => <option key={r.kind} value={r.kind}>{r.label}</option>)}
      </select>
      <button class="btn sm" type="button" disabled={busy || kind === ''} onClick={() => { add(kind); setKind(''); }}>Ask first</button>
    </div>
  );
}

/** `heading`, when given, sets the list in a titled section of a card, as a connection's. */
export function AsksFirst({ connection, heading }: { connection: number | null; heading?: string }) {
  const scope = scopeOf(connection);
  useEffect(() => {
    void loadTrust(scope);
    return () => void (scope.said.value = null);
  }, [connection]);
  const t = scope.settings.value;
  const state = scope.state.value;
  const busy = scope.saving.value !== null;
  const said = scope.said.value;
  if (state === 'ready' && t && t.rows.length === 0) return null;
  const list = t ? asking(t.rows) : [];
  const body = (
    <div class="hh-trust">
      {state === 'loading' && <span class="meta">Reading what asks first…</span>}
      {state === 'failed' && (
        <p><span class="unk">couldn't read what asks first</span>{' '}
          <button class="btn sm ghost" type="button" onClick={() => void loadTrust(scope)}>Try again</button></p>
      )}
      {state === 'ready' && t && (
        <>
          {list.length === 0 ? <p class="meta">Nothing asks first here. She does these on her own.</p> : (
            <ul class="hh-trust-list">
              {list.map((r) => <Asked key={r.kind} row={r} busy={busy} onRemove={() => void setTrust(scope, r.kind, 'act')} />)}
            </ul>
          )}
          <Add rows={addable(t.rows)} busy={busy} add={(kind) => void setTrust(scope, kind, 'offer')} />
          {busy && <span class="meta" role="status">Saving…</span>}
          {said && <div class={said === 'saved' ? 'dc-note' : 'dc-note bad'} role={said === 'saved' ? 'status' : 'alert'}><span>{SAID[said]}</span></div>}
        </>
      )}
    </div>
  );
  return heading === undefined ? body : <section class="rr-settings" aria-label={heading}><h3 class="label">{heading}</h3>{body}</section>;
}
