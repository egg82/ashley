// Lock a device out: Hold to revoke, in red, for an admin; a member sees who can.
import { useState } from 'preact/hooks';
import { revokeDevice, type Refusal } from '../../api/deviceWrites';
import type { ListedDevice } from '../../api/types';
import { HoldToForget } from '../memory/HoldToForget';
import { AdminTag } from '../../components/AdminTag';
import { loadDevices, selected } from './devices';
import { said } from './says';

export function Revoke({ d, admin }: { d: ListedDevice; admin: boolean }) {
  const [p, setP] = useState(0);
  const [busy, setBusy] = useState(false);
  const [refused, setRefused] = useState<Refusal | null>(null);
  const revoke = async () => {
    setBusy(true);
    const got = await revokeDevice(d.id);
    setBusy(false);
    if (got === 'ok' || got === 'not_found') {
      selected.value = null;
      await loadDevices();
    } else setRefused(got);
  };
  return (
    <section class="dv-sec">
      <span class="label">Lock it out {!admin && <AdminTag />}</span>
      {admin ? (
        <div class="rv" style={{ '--p': p }}>
          <HoldToForget label="Hold to revoke" describedBy="revoke-how" disabled={busy} onProgress={setP} onDone={() => void revoke()} />
          <p id="revoke-how" class="meta">Hold for about a second. Its token stops signing in at once. To bring it back, add it again.</p>
          {refused && <p class="dc-note bad" role="alert">{said(refused)}</p>}
        </div>
      ) : (
        <p class="meta">An admin can revoke a device.</p>
      )}
    </section>
  );
}
