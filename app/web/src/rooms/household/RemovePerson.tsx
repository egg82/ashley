// An admin's Remove on another person's row, the confirmation that says what it touches, and the removed with Put back.
// Nobody else sees any of it.
import { useEffect, useRef } from 'preact/hooks';
import type { Person, RemovedPerson } from '../../api/types';
import { person as me } from '../../session/session';
import { loadWork } from '../../session/work';
import { loadPeople, people, peopleState } from './people';
import { type Asking, ask, asking, loadRemoved, putBack, refused, remove, removed, setShowRemoved, showRemoved, working } from './removal';
import { day, dayAndTime, putBackUntil, theirs } from './removalWords';
import { loadWaiting } from './waiting';

const reread = () => Promise.all([loadPeople(), loadWaiting(), loadWork()]);

function Refused({ id }: { id: number }) {
  const said = refused.value;
  if (said?.id !== id) return null;
  return <p class="dc-note bad hh-refused" role="alert">{said.text}</p>;
}

export function RemovePerson({ p }: { p: Person }) {
  if (!me.value?.admin || p.id === me.value.id) return null;
  return (
    <>
      <button class="btn sm ghost" type="button" aria-label={`Remove ${p.name}`} aria-haspopup="dialog" disabled={working.value}
        onClick={() => void ask(p, reread)}>Remove</button>
      <Refused id={p.id} />
    </>
  );
}

function Touches({ name, preview }: { name: string; preview: Asking['preview'] }) {
  if (preview === 'reading') return <p class="meta">Reading what is theirs…</p>;
  if (preview === 'unread') {
    return (
      <>
        <p class="unk">couldn't read what is theirs</p>
        <p>You can still remove {name}. The list of removed people shows until when you can put them back. After that, what is theirs
          alone is erased for good. Their name stays on what they shared, and automations they installed keep running.</p>
      </>
    );
  }
  const counted = theirs(preview);
  return (
    <>
      <p>{putBackUntil(preview.keep_days, new Date(), counted.length > 0)}</p>
      {counted.length === 0 ? <p>They have nothing of their own here.</p> : (
        <>
          <ul>{counted.map((line) => <li key={line}>{line}</li>)}</ul>
          <p>Until then, nobody can open any of it.</p>
        </>
      )}
      <p>Their name stays on what they shared.</p>
      {preview.automations === null && (
        <p>Couldn't ask Home Assistant which of their automations it still has. Any it has keep running.</p>
      )}
      {preview.automations !== null && preview.automations.length > 0 && (
        <>
          <p>Automations they installed keep running:</p>
          <ul>{preview.automations.map((a) => <li key={a.automation_id}>{a.name}</li>)}</ul>
        </>
      )}
      {preview.proton_mailbox && <p>Proton Bridge keeps syncing their mailbox until its account is signed out.</p>}
    </>
  );
}

function Confirm({ at }: { at: Asking }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const close = () => {
    asking.value = null;
  };
  useEffect(() => {
    const d = dialog.current!;
    d.showModal();
    d.addEventListener('close', close);
    return () => {
      d.removeEventListener('close', close);
      if (d.open) d.close();
    };
  }, []);
  const { person, preview } = at;
  return (
    <dialog class="cn-dialog hh-remove" ref={dialog} aria-label={`Remove ${person.name}?`}
      onClick={(e) => e.target === dialog.current && close()}>
      <div class="cn-dhead">
        <h2>Remove {person.name}?</h2>
        <button class="btn sm ghost" type="button" aria-label="Close" onClick={close}>✕</button>
      </div>
      <div class="cn-dbody">
        <p>{person.name} is signed out at once.</p>
        <Touches name={person.name} preview={preview} />
        <div class="hh-remove-acts">
          <button class="btn sm danger" type="button" disabled={preview === 'reading' || working.value}
            onClick={() => void remove(person.id, reread)}>{working.value ? 'Removing…' : 'Remove them'}</button>
          <button class="btn sm ghost" type="button" onClick={close}>Keep them</button>
        </div>
      </div>
    </dialog>
  );
}

export function RemoveDialog() {
  const at = asking.value;
  return at && me.value?.admin ? <Confirm key={at.person.id} at={at} /> : null;
}

function Gone({ p }: { p: RemovedPerson }) {
  return (
    <div class="hh-wait dismissed">
      <div class="hh-wait-t">
        <span><b>{p.name}</b> was removed</span>
        <span class="meta">
          {day(new Date(p.removed_at))} · {p.removed_by ? `by ${p.removed_by.name}` : "who removed them wasn't recorded"}
          {p.expired
            ? ' · too late to put back; what was theirs alone is being erased'
            : ` · can be put back until ${dayAndTime(new Date(p.restorable_until))}, then what was theirs alone is erased for good`}
        </span>
      </div>
      {!p.expired && (
        <button class="btn sm ghost" type="button" aria-label={`Put ${p.name} back`} disabled={working.value}
          onClick={() => void putBack(p.id, reread)}>Put back</button>
      )}
      <Refused id={p.id} />
    </div>
  );
}

function List() {
  const list = removed.value;
  if (list === 'reading') return <span class="meta">Reading who was removed…</span>;
  if (list === 'failed') {
    return (
      <div class="hh-wait-acts">
        <span class="unk">couldn't read who was removed</span>
        <button class="btn sm ghost" type="button" onClick={() => void loadRemoved()}>Try again</button>
      </div>
    );
  }
  if (list.length === 0) return <span class="meta">Nobody has been removed.</span>;
  return <>{list.map((p) => <Gone key={p.id} p={p} />)}</>;
}

/** A refusal about someone who is on neither list any more, which no row can carry. */
function Unplaced() {
  const id = refused.value?.id;
  if (id === undefined || peopleState.value !== 'ready' || people.value.some((p) => p.id === id)) return null;
  const list = removed.value;
  if (showRemoved.value && Array.isArray(list) && list.some((p) => p.id === id)) return null;
  return <Refused id={id} />;
}

export function RemovedRows() {
  if (!me.value?.admin) return null;
  return (
    <>
      <Unplaced />
      <label class="hh-dismissed">
        <input type="checkbox" checked={showRemoved.value} onChange={(e) => void setShowRemoved(e.currentTarget.checked)} />
        <span class="meta">Show removed</span>
      </label>
      {showRemoved.value && <div class="hh-removed" role="group" aria-label="Removed people"><List /></div>}
    </>
  );
}
