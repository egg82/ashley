// A dashed card to add someone to the household: an admin types a name; a member sees it hatched with who can.
import { useState } from 'preact/hooks';
import { person as me } from '../../session/session';
import { AdminTag } from '../../components/AdminTag';
import { busy, newPerson } from './waiting';

export function AddPerson() {
  const [name, setName] = useState('');
  if (!me.value?.admin) {
    return (
      <div class="hh-add-person hatched">
        <span class="meta">An admin adds people.</span>
        <AdminTag />
      </div>
    );
  }
  return (
    <form class="hh-add-person" onSubmit={(e) => { e.preventDefault(); void newPerson(name).then(() => setName('')); }}>
      <input class="hh-in" type="text" aria-label="Name of someone new" placeholder="Name of someone new" value={name}
        maxLength={80} autocomplete="off" onInput={(e) => setName(e.currentTarget.value)} />
      <button class="btn sm" type="submit" disabled={name.trim() === '' || busy.value}>Add person</button>
      <span class="meta">They can sign in once a sign-in is mapped to them.</span>
    </form>
  );
}
