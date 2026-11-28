// Whether a plain text screen shows touch controls, any member's to say, and the way into its editor once it does.
import { useState } from 'preact/hooks';
import { putTakesControls, type Refusal } from '../../api/deviceWrites';
import type { ListedDevice } from '../../api/types';
import { editing, replaceDevice } from './devices';
import { said } from './says';

export function TouchControls({ d }: { d: ListedDevice }) {
  const [busy, setBusy] = useState(false);
  const [refused, setRefused] = useState<Refusal | null>(null);
  const set = async (takes: boolean) => {
    if (takes === d.takes_controls || busy) return;
    setBusy(true);
    setRefused(null);
    const got = await putTakesControls(d.id, takes);
    setBusy(false);
    if (typeof got === 'string') setRefused(got);
    else replaceDevice(got);
  };
  return (
    <section class="dv-sec">
      <span class="label" id="tc-label">Touch controls</span>
      <div class="dc-act">
        <div class="seg" role="group" aria-labelledby="tc-label">
          <button type="button" aria-pressed={!d.takes_controls} disabled={busy} onClick={() => void set(false)}>Off</button>
          <button type="button" aria-pressed={d.takes_controls} disabled={busy} onClick={() => void set(true)}>On</button>
        </div>
        {d.takes_controls && <button class="btn sm" type="button" onClick={() => (editing.value = true)}>Edit controls</button>}
      </div>
      {refused && <p class="dc-note bad" role="alert">{said(refused)}</p>}
    </section>
  );
}
