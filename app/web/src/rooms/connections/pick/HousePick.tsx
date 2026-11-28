// The household's device that is its Home Assistant, the one whose token may hand in wakes. An admin picks it from the
// plain devices; a member sees it said and the picker hatched. Once one is set it stays: moving it is revoking that device.
import { useEffect, useState } from 'preact/hooks';
import { putHouseDevice } from '../../../api/connectionDevices';
import { getDevices } from '../../../api/client';
import type { ListedDevice } from '../../../api/types';
import { AdminTag } from '../../../components/AdminTag';
import { houseCandidates, houseOf, said } from './pick';

type Read = { state: 'loading' } | { state: 'unknown' } | { state: 'ready'; devices: ListedDevice[] };

export function HousePick({ id, admin }: { id: number; admin: boolean }) {
  const [read, setRead] = useState<Read>({ state: 'loading' });
  const [chosen, setChosen] = useState('');
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<{ tone: 'ok' | 'bad'; text: string } | null>(null);
  const load = () => getDevices().then((got) => setRead({ state: 'ready', devices: got.devices }), () => setRead({ state: 'unknown' }));
  useEffect(() => { void load(); }, [id]);
  const save = async () => {
    setBusy(true);
    const got = await putHouseDevice(id, Number(chosen));
    setBusy(false);
    if (got !== 'ok') return setNote({ tone: 'bad', text: said(got) });
    setChosen('');
    setNote({ tone: 'ok', text: 'Saved. Its token may hand in wakes now.' });
    await load();
  };
  const devices = read.state === 'ready' ? read.devices : [];
  const house = houseOf(devices);
  const options = houseCandidates(devices);
  return (
    <section class="pk-sec" aria-label="The house device">
      <span class="label">The house device {!admin && <AdminTag />}</span>
      {read.state === 'unknown' && (
        <div class="dc-act"><span class="unk">couldn’t read the devices</span><button class="btn sm ghost" type="button" onClick={() => void load()}>Try again</button></div>
      )}
      {read.state === 'ready' && house && <p class="pk-says">Wakes come in from <b>{house.name}</b>. To move it, revoke that device and pick another.</p>}
      {read.state === 'ready' && !house && (
        <fieldset class={`pk-fields${admin ? '' : ' hatched'}`} disabled={!admin || busy}>
          <label class="pk-field"><span class="meta">The device Home Assistant signs in as</span>
            <select value={chosen} onChange={(e) => { setChosen(e.currentTarget.value); setNote(null); }}>
              <option value="">{admin ? (options.length ? 'Pick a device' : 'No plain device to pick') : '—'}</option>
              {admin && options.map((d) => <option key={d.id} value={d.id}>{d.place ? `${d.name} · ${d.place}` : d.name}</option>)}
            </select>
          </label>
          {admin && <button class="btn sm" type="button" disabled={busy || !chosen} onClick={() => void save()}>Save</button>}
        </fieldset>
      )}
      {note && <p class={`dc-note ${note.tone}`} role="status">{note.text}</p>}
    </section>
  );
}
