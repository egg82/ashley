// Adding a device: the form, then its token, which is shown once. Only the token's SHA-256 is stored, so closing the
// panel is the last time anyone can read it.
import { useState } from 'preact/hooks';
import { addDevice, type Refusal } from '../../api/deviceWrites';
import { blank, type Draft, ready, requestOf } from './deviceDraft';
import { adding, devices, loadDevices, selected } from './devices';
import { said } from './says';

const WHO: [Draft['audience'], string][] = [['household', 'Shared'], ["present", "Whoever's there"]];
const IT: [Draft['medium'], string][] = [['text', 'Shows text'], ['spoken', 'Hears and speaks']];

function Pick<T extends string>({ label, options, value, onPick }: { label: string; options: [T, string][]; value: T; onPick: (v: T) => void }) {
  return (
    <div class="dv-field">
      <span class="meta" id={`add-${label}`}>{label}</span>
      <div class="seg" role="group" aria-labelledby={`add-${label}`}>
        {options.map(([v, text]) => <button key={v} type="button" aria-pressed={value === v} onClick={() => onPick(v)}>{text}</button>)}
      </div>
    </div>
  );
}

export function AddDevice() {
  const places = [...new Set(devices.value.map((d) => d.place.trim()))];
  const [draft, setDraft] = useState<Draft>(blank(places[0] ?? ''));
  const [busy, setBusy] = useState(false);
  const [refused, setRefused] = useState<Refusal | null>(null);
  const set = (change: Partial<Draft>) => setDraft((d) => ({ ...d, ...change }));
  const submit = async (e: Event) => {
    e.preventDefault();
    if (busy || !ready(draft)) return;
    setBusy(true);
    const got = await addDevice(requestOf(draft));
    setBusy(false);
    if (typeof got === 'string') return setRefused(got);
    adding.value = { token: got.token, id: got.listed.id, name: got.listed.name, place: got.listed.place };
    await loadDevices();
  };
  return (
    <form class="panel dv" onSubmit={(e) => void submit(e)}>
      <div class="dv-head">
        <h2>Add a device</h2>
        <span class="meta">A tablet, a speaker or a screen that signs in with its own token.</span>
      </div>
      <label class="dv-field"><span class="meta">Name</span>
        <input autoFocus value={draft.name} maxLength={100} placeholder="Living room tablet" onInput={(e) => set({ name: e.currentTarget.value })} />
      </label>
      <label class="dv-field"><span class="meta">Room</span>
        <input value={draft.place} maxLength={100} list="add-places" placeholder="Living room" onInput={(e) => set({ place: e.currentTarget.value })} />
        <datalist id="add-places">{places.map((p) => <option key={p} value={p} />)}</datalist>
      </label>
      <Pick label="Who it's for" options={WHO} value={draft.audience} onPick={(audience) => set({ audience })} />
      <Pick label="It" options={IT} value={draft.medium} onPick={(medium) => set({ medium })} />
      {draft.medium === 'text' && (
        <label class="dv-check"><input type="checkbox" checked={draft.controls} onChange={(e) => set({ controls: e.currentTarget.checked })} /> shows touch controls</label>
      )}
      <label class="dv-check"><input type="checkbox" checked={draft.forgotten} onChange={(e) => set({ forgotten: e.currentTarget.checked })} /> keep it out of her memory (tests)</label>
      {refused && <p class="dc-note bad" role="alert">{said(refused)}</p>}
      <div class="dc-act">
        <button class="btn primary" type="submit" disabled={busy || !ready(draft)}>Add and show its token</button>
        <button class="btn ghost" type="button" onClick={() => (adding.value = null)}>Cancel</button>
      </div>
    </form>
  );
}

export function TokenShown({ shown }: { shown: Exclude<NonNullable<typeof adding.value>, 'form'> }) {
  const [copied, setCopied] = useState<'yes' | 'no' | null>(null);
  const copy = () => navigator.clipboard.writeText(shown.token).then(() => setCopied('yes'), () => setCopied('no'));
  const done = () => {
    selected.value = shown.id;
    adding.value = null;
  };
  return (
    <div class="panel dv">
      <div class="dv-head">
        <h2>{shown.name} is added</h2>
        <span class="meta">In {shown.place}</span>
      </div>
      <div class="dv-token" role="group" aria-label="Its token">
        <span class="label warm">Its token · shown once</span>
        <code>{shown.token}</code>
        <div class="dc-act">
          <button class="btn sm" type="button" onClick={() => void copy()}>{copied === 'yes' ? 'Copied' : 'Copy'}</button>
          <span class="meta dv-token-says" role="status">
            {copied === 'no' ? "Couldn't copy. Select it and copy by hand." : 'Paste it into the device now. After you close this, no one can see it again.'}
          </span>
          <button class="btn sm" type="button" onClick={done}>I've put it in</button>
        </div>
      </div>
    </div>
  );
}
