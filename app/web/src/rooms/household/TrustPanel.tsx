// A person's own approvals: what she checks with them first, for what she does on her own that goes through no service
// (her reminders). What goes through a connection is asked first on that connection's card in Connections.
import { useEffect } from 'preact/hooks';
import type { TrustRow } from '../../api/types';
import { SAID } from './AsksFirst';
import { loadTrust, scopeOf, setTrust } from './trust';
import { RULE, rowState } from './trustChoices';

const OWN = scopeOf(null);

function Row({ row, busy }: { row: TrustRow; busy: boolean }) {
  const s = rowState(row);
  const choose = (value: TrustRow['value']) => { if (value !== s.value) void setTrust(OWN, row.kind, value); };
  return (
    <li class="hh-tr">
      <span class="hh-tr-what" id={`hh-tr-${row.kind}`}>{row.label}</span>
      <span class={s.locked ? 'seg locked' : 'seg'} role="group" aria-labelledby={`hh-tr-${row.kind}`}>
        <button type="button" aria-pressed={s.value === 'act'} disabled={busy || s.locked !== null} onClick={() => choose('act')}>Just does it</button>
        <button type="button" aria-pressed={s.value === 'offer'} disabled={busy || s.locked !== null} onClick={() => choose('offer')}>Asks first</button>
      </span>
      <span class={s.source === 'you set this' ? 'hh-tr-why you' : 'hh-tr-why'}>{s.locked ?? s.source}</span>
    </li>
  );
}

export function TrustPanel() {
  useEffect(() => {
    void loadTrust(OWN);
    return () => void (OWN.said.value = null);
  }, []);
  const t = OWN.settings.value;
  const state = OWN.state.value;
  const busy = OWN.saving.value !== null;
  const said = OWN.said.value;
  return (
    <section class="panel hh-trustp" aria-labelledby="hh-trust-h">
      <div class="ph"><h3 id="hh-trust-h">What she does without asking</h3></div>
      <div class="dc-body">
        <p class="hh-say-her">{RULE}</p>
        {state === 'loading' && <span class="meta">Reading what asks first…</span>}
        {state === 'failed' && (
          <p><span class="unk">couldn't read what asks first</span>{' '}
            <button class="btn sm ghost" type="button" onClick={() => void loadTrust(OWN)}>Try again</button></p>
        )}
        {state === 'ready' && t && (
          <>
            <ul class="hh-tr-list">{t.rows.map((r) => <Row key={r.kind} row={r} busy={busy} />)}</ul>
            {said && <div class={said === 'saved' ? 'dc-note' : 'dc-note bad'} role={said === 'saved' ? 'status' : 'alert'}><span>{SAID[said]}</span></div>}
            <p class="meta">If you asked for it, she does it either way. “Asks first” puts it on your board for you to agree.</p>
          </>
        )}
      </div>
    </section>
  );
}
