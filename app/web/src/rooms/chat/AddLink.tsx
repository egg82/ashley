// "Add a link or camera", beside attach: an address, an optional title, and for a video where it starts, with Site or Video
// picked by the person (`link.ts`), or one of the household's cameras (`CameraPick.tsx`). The server keeps it as a turn of
// its own, as a dropped file (`drop.ts`).
import { useLocation } from 'preact-iso';
import { useState } from 'preact/hooks';
import { whyNot } from '../workshop/pieces/why';
import { addLink, parseStart, type LinkKind } from './link';
import { CameraPick } from './CameraPick';
import { refresh, summary } from './openChat';

const KINDS: readonly [LinkKind | 'camera', string][] = [['site', 'Site'], ['video', 'Video'], ['camera', 'Camera']];

function LinkForm({ done }: { done: () => void }) {
  const { route } = useLocation();
  const [kind, setKind] = useState<LinkKind | 'camera'>('site');
  const [address, setAddress] = useState('');
  const [title, setTitle] = useState('');
  const [startText, setStartText] = useState('');
  const [failed, setFailed] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const start = kind === 'video' ? parseStart(startText) : 0;
  const ready = address.trim() !== '' && start !== null;
  const typing = (set: (v: string) => void) => (e: { currentTarget: HTMLInputElement }) => {
    setFailed(null);
    set(e.currentTarget.value);
  };
  const placed = async (chat: number, piece: number | null) => {
    await refresh();
    done();
    if (piece !== null && summary.value?.id === chat) route(`/chat/${chat}#piece-${piece}`);
  };
  const submit = async (e: Event) => {
    e.preventDefault();
    const chat = summary.value?.id;
    if (kind === 'camera' || busy || !ready || chat === undefined) return;
    setBusy(true);
    const got = await addLink(chat, { kind, url: address, title, start: start || null });
    if (!got.ok) {
      setFailed(whyNot(got.why));
      setBusy(false);
      return;
    }
    await placed(chat, got.piece);
  };
  return (
    <form class="link-form" aria-label="Add a link" onSubmit={(e) => void submit(e)}>
      <div class="seg" role="group" aria-label="Kind">
        {KINDS.map(([name, label]) => (
          <button key={name} type="button" aria-pressed={kind === name} onClick={() => { setFailed(null); setKind(name); }}>{label}</button>
        ))}
      </div>
      {kind === 'camera' ? <CameraPick added={placed} done={done} /> : <>
        <input autoFocus class="pedit-title" type="text" inputMode="url" autocomplete="off" value={address} placeholder="https://" aria-label="Address"
          aria-invalid={failed !== null} onInput={typing(setAddress)} />
        {failed && <p class="pedit-err" role="alert">{failed}</p>}
        <input class="pedit-title" value={title} placeholder="Title (optional)" aria-label="Title"
          onInput={typing(setTitle)} />
        {kind === 'video' && (
          <input class="pedit-title" value={startText} placeholder="Starts at (1:30, or seconds)" aria-label="Starts at"
            aria-invalid={start === null} onInput={typing(setStartText)} />
        )}
        {start === null && <p class="pedit-err" role="alert">Starts at is seconds, or minutes:seconds.</p>}
        <div class="pedit-acts">
          <button class="btn sm primary" type="submit" disabled={busy || !ready}>Add</button>
          <button class="btn sm ghost" type="button" onClick={done}>Cancel</button>
        </div>
      </>}
    </form>
  );
}

export function AddLink({ disabled }: { disabled: boolean }) {
  const [open, setOpen] = useState(false);
  if (open) return <LinkForm done={() => setOpen(false)} />;
  return (
    <div class="pocket-attach">
      <button class="btn" type="button" disabled={disabled} onClick={() => setOpen(true)}>Add a link or camera</button>
    </div>
  );
}
