// The pieces pinned on a screen, which she leaves where they are; any member lets one go.
import { useEffect, useState } from 'preact/hooks';
import { getDevicePins, unpinDevicePiece } from '../../api/kioskArrange';
import type { DevicePins } from '../../api/types';

export function Pins({ id }: { id: number }) {
  const [pins, setPins] = useState<DevicePins['pins'] | null>(null);
  const [failed, setFailed] = useState<'read' | 'unpin' | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    getDevicePins(id).then((got) => setPins(got.pins), () => setFailed('read'));
  }, [id]);
  const unpin = async (piece: number) => {
    setBusy(true);
    setFailed(null);
    try {
      setPins((await unpinDevicePiece(id, piece)).pins);
    } catch {
      setFailed('unpin');
    }
    setBusy(false);
  };
  return (
    <section class="dv-sec">
      <span class="label">Pinned on its screen</span>
      {pins?.length === 0 && <p class="dc-note">Nothing is pinned.</p>}
      {pins && pins.length > 0 && (
        <ul class="dv-pins">
          {pins.map((p) => (
            <li key={p.piece_id}>
              <span>{p.label}<span class="meta">{p.pinned_here ? 'pinned at the screen' : 'pinned'}</span></span>
              <button class="btn sm" type="button" disabled={busy} aria-label={`Unpin ${p.label}`} onClick={() => void unpin(p.piece_id)}>Unpin</button>
            </li>
          ))}
        </ul>
      )}
      {failed && <p class="dc-note bad" role="alert">{failed === 'read' ? "The pins can't be read right now." : "That didn't unpin. Try again."}</p>}
    </section>
  );
}
