// The camera choice of "Add a link or camera" (`AddLink.tsx`): the household's cameras, one picked and put into the chat.
import { useEffect, useState } from 'preact/hooks';
import { cameraInChat, houseCameras, type HouseCameras } from '../../api/cameras';
import { summary } from './openChat';

export function CameraPick({ added, done }: { added: (chat: number, piece: number | null) => Promise<void>; done: () => void }) {
  const [found, setFound] = useState<HouseCameras | null>(null);
  const [at, setAt] = useState(0);
  const [failed, setFailed] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    houseCameras().then(setFound, () => setFailed("Couldn't read the cameras. Try again."));
  }, []);
  const camera = found?.cameras[at];
  const add = async () => {
    const chat = summary.value?.id;
    if (!camera || busy || chat === undefined) return;
    setBusy(true);
    try {
      await added(chat, (await cameraInChat(chat, camera)).piece_id);
    } catch {
      setFailed("Couldn't add that camera. Try again.");
      setBusy(false);
    }
  };
  return (
    <>
      {!found && !failed && <p class="meta">Reading the cameras…</p>}
      {found && found.cameras.length === 0 && !found.unread && <p class="meta">No camera is connected, or none is switched on for her to see.</p>}
      {found?.unread && <p class="meta">A camera service didn't answer, so some may be missing.</p>}
      {camera && (
        <select class="pedit-title" aria-label="Camera" value={at} onChange={(e) => setAt(Number(e.currentTarget.value))}>
          {found!.cameras.map((c, i) => <option key={`${c.connection}/${c.camera}`} value={i}>{c.title}</option>)}
        </select>
      )}
      {failed && <p class="pedit-err" role="alert">{failed}</p>}
      <div class="pedit-acts">
        <button class="btn sm primary" type="button" disabled={busy || !camera} onClick={() => void add()}>Add</button>
        <button class="btn sm ghost" type="button" onClick={done}>Cancel</button>
      </div>
    </>
  );
}
