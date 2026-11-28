// The sign-ins the provider vouched for that no person has: an admin maps one to a person or a new one and lets it in, or
// says it is not the household's. A refused account's username is an admin's to see, so a member sees only who acts.
import { useState } from 'preact/hooks';
import type { WaitingSignin } from '../../api/types';
import { person as me } from '../../session/session';
import { AdminTag } from '../../components/AdminTag';
import { people } from './people';
import { triedAgo } from './tried';
import { useNow } from './useNow';
import { busy, letIn, notOurs, showDismissed, waiting } from './waiting';

const NEW = '+';

function Choose({ w }: { w: WaitingSignin }) {
  const [pick, setPick] = useState('');
  const [name, setName] = useState(w.username);
  const fresh = pick === NEW;
  const ready = pick !== '' && (!fresh || name.trim() !== '');
  const go = () => void letIn(w.signin_id, fresh ? { name } : { person_id: Number(pick) });
  return (
    <div class="hh-wait-acts">
      <select class="hh-in" aria-label={`Map ${w.username || 'this sign-in'} to`} value={pick}
        onChange={(e) => setPick(e.currentTarget.value)}>
        <option value="">Map to person…</option>
        {people.value.map((p) => <option key={p.id} value={String(p.id)}>{p.name}</option>)}
        <option value={NEW}>A new person</option>
      </select>
      {fresh && (
        <input class="hh-in" type="text" aria-label="Name of the new person" value={name} maxLength={80} autocomplete="off"
          onInput={(e) => setName(e.currentTarget.value)} />
      )}
      <button class="btn sm" type="button" disabled={!ready || busy.value} onClick={go}>Let in</button>
      <button class="btn sm ghost" type="button" disabled={busy.value} onClick={() => void notOurs(w.signin_id, true)}>Not ours</button>
    </div>
  );
}

function Row({ w }: { w: WaitingSignin }) {
  const who = w.username || 'An unnamed account';
  const now = useNow(60_000).getTime();
  return (
    <div class={w.dismissed ? 'hh-wait dismissed' : 'hh-wait'}>
      <div class="hh-wait-t">
        <span><b>{who}</b>{w.dismissed ? ' was dismissed' : ' is waiting to be let in'}</span>
        <span class="meta">sign-in provider · last tried {triedAgo(w.last_tried_at, now)} · no person has this sign-in</span>
      </div>
      {!w.dismissed && <Choose w={w} />}
      {w.dismissed && (
        <button class="btn sm ghost" type="button" disabled={busy.value} onClick={() => void notOurs(w.signin_id, false)}>Bring back</button>
      )}
    </div>
  );
}

export function WaitingRows() {
  if (!me.value?.admin) {
    return (
      <div class="hh-waiting hatched" role="group" aria-label="Sign-ins waiting to be let in">
        <span class="label">Waiting to be let in</span>
        <span class="meta">An admin sees who is waiting and lets them in. <AdminTag /></span>
      </div>
    );
  }
  if (waiting.value.length === 0) return showDismissed.value ? <p class="meta hh-wait-none">Nothing is waiting or dismissed.</p> : null;
  return (
    <div class="hh-waiting" role="group" aria-label="Waiting to be let in">
      <span class="label">Waiting to be let in</span>
      {waiting.value.map((w) => <Row key={w.signin_id} w={w} />)}
    </div>
  );
}
