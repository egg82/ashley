// An admin's tools for one other person, opened from their row: forget their voice (red, and asks once more) and map their
// Discord account. A member sees the same row's button hatched and disabled with the admin tag, never hidden.
import { useMemo, useState } from 'preact/hooks';
import type { Person } from '../../api/types';
import { AdminTag } from '../../components/AdminTag';
import { person as me } from '../../session/session';
import { forgetFlow } from '../memory/forgetFlow';
import { looksLikeDiscordId } from './discordId.ts';
import { forgetTheirVoice, mapTheirDiscord, opened, said } from './theirTools';

function Voice({ p }: { p: Person }) {
  const flow = useMemo(() => forgetFlow(() => forgetTheirVoice(p.id)), [p.id]);
  const busy = flow.step.value === 'busy';
  return (
    <div class="hh-pa-row">
      <span class="label">Voice</span>
      {flow.step.value === 'idle' ? (
        <button class="btn sm ghost" type="button" onClick={flow.ask}>Forget their voice</button>
      ) : (
        <div class="voice-sure" role="group" aria-label={`Forget every voiceprint of ${p.name}`}>
          <span class="meta">Deletes every print of {p.name}'s voice, on every speaker. This can't be taken back.</span>
          <button class="btn sm danger" type="button" disabled={busy} onClick={() => void flow.confirm()}>Forget them all</button>
          <button class="btn sm ghost" type="button" disabled={busy} onClick={flow.keep}>Keep</button>
        </div>
      )}
      {flow.failed.value && <span class="err" role="alert">Couldn't forget it just now. Try again.</span>}
    </div>
  );
}

function Discord({ p }: { p: Person }) {
  const [id, setId] = useState('');
  const [sending, setSending] = useState(false);
  const send = async () => {
    setSending(true);
    if (await mapTheirDiscord(p.id, id)) setId('');
    setSending(false);
  };
  return (
    <form class="hh-pa-row" onSubmit={(e) => { e.preventDefault(); void send(); }}>
      <span class="label">Discord</span>
      <input class="hh-in" type="text" inputMode="numeric" aria-label={`Discord user id of ${p.name}`} placeholder="Their Discord user id"
        value={id} maxLength={20} autocomplete="off" onInput={(e) => setId(e.currentTarget.value)} />
      <button class="btn sm" type="submit" disabled={!looksLikeDiscordId(id) || sending}>Map account</button>
    </form>
  );
}

export function PersonAdmin({ p }: { p: Person }) {
  if (p.id === me.value?.id) return null;
  if (!me.value?.admin) {
    return (
      <span class="hh-pa-hatched hatched" aria-label={`Voice and sign-ins of ${p.name}`}>
        <button class="btn sm ghost" type="button" disabled>Voice and sign-ins</button>
        <AdminTag />
      </span>
    );
  }
  const open = opened.value === p.id;
  const note = said.value?.id === p.id ? said.value : null;
  return (
    <>
      <button class="btn sm ghost" type="button" aria-expanded={open} onClick={() => (opened.value = open ? null : p.id)}>
        Voice and sign-ins
      </button>
      {open && (
        <div class="hh-pa">
          <Voice p={p} />
          <Discord p={p} />
          {note && <p class={note.bad ? 'dc-note bad' : 'meta'} role={note.bad ? 'alert' : 'status'}>{note.text}</p>}
        </div>
      )}
    </>
  );
}
