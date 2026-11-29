// A spoken device's satellite settings: its host and the room speaker her reply plays on. An admin changes them; a member
// sees the fields hatched and disabled, with the values withheld.
import { useEffect, useState } from 'preact/hooks';
import { getSatellite, putSatellite, type Refusal } from '../../api/deviceWrites';
import type { ListedDevice } from '../../api/types';
import { AdminTag } from '../../components/AdminTag';
import { loadWork } from '../../session/work';
import { speakers } from './controls';
import { loadDevices } from './devices';
import { said } from './says';

type Read = { state: 'loading' } | { state: 'failed' } | { state: 'ready'; host: string; speaker: string };

export function Satellite({ d, admin }: { d: ListedDevice; admin: boolean }) {
  const [read, setRead] = useState<Read>({ state: 'loading' });
  const [host, setHost] = useState('');
  const [speaker, setSpeaker] = useState('');
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<{ tone: 'ok' | 'bad'; text: string } | null>(null);
  useEffect(() => {
    setNote(null);
    if (!admin) return;
    let live = true;
    setRead({ state: 'loading' });
    getSatellite(d.id).then(
      (got) => live && (setHost(got.host ?? ''), setSpeaker(got.room_speaker ?? ''), setRead({ state: 'ready', host: got.host ?? '', speaker: got.room_speaker ?? '' })),
      () => live && setRead({ state: 'failed' }),
    );
    return () => { live = false; };
  }, [d.id, admin]);
  const save = async () => {
    setBusy(true);
    const got = await putSatellite(d.id, { host: host.trim(), room_speaker: speaker || null });
    setBusy(false);
    if (typeof got === 'string') return setNote({ tone: 'bad', text: said(got as Refusal) });
    setRead({ state: 'ready', host: got.host ?? '', speaker: got.room_speaker ?? '' });
    setNote({ tone: 'ok', text: 'Saved.' });
    await Promise.all([loadDevices(), loadWork()]);
  };
  const entities = speakers.value.state === 'ready' ? speakers.value.lights : [];
  const known = entities.some((e) => e.entity_id === speaker);
  const changed = read.state === 'ready' && (read.host !== host.trim() || read.speaker !== speaker);
  return (
    <section class="dv-sec">
      <span class="label">Satellite {!admin && <AdminTag />}</span>
      <fieldset class={`dv-fields${admin ? '' : ' hatched'}`} disabled={!admin || read.state !== 'ready' || busy}>
        <label class="dv-field"><span class="meta">Host</span>
          <input value={host} maxLength={255} autoComplete="off" onInput={(e) => setHost(e.currentTarget.value)} />
        </label>
        <label class="dv-field"><span class="meta">Her reply plays on</span>
          <select value={speaker} onChange={(e) => setSpeaker(e.currentTarget.value)}>
            <option value="">{admin ? 'Its own speaker' : '—'}</option>
            {speaker && !known && <option value={speaker}>{speaker}</option>}
            {entities.map((e) => <option key={e.entity_id} value={e.entity_id}>{e.name}</option>)}
          </select>
        </label>
        {admin && <button class="btn sm" type="button" disabled={busy || !host.trim() || !changed} onClick={() => void save()}>Save</button>}
      </fieldset>
      {admin && read.state === 'failed' && <span class="unk">Couldn't read its settings</span>}
      {admin && d.form === 'other' && read.state === 'ready' && !read.host && <p class="meta">No host yet, so it can't hear her until it has one.</p>}
      {note && <p class={`dc-note ${note.tone}`} role="status">{note.text}</p>}
    </section>
  );
}
