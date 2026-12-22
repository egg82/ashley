// "Add a link", beside attach: an address, an optional title, and for a video where it starts, with Site or Video picked
// by the person (`link.ts`). Offered only once the chat has a bench and a message of the person's to draw it under.
import { useLocation } from 'preact-iso';
import { useState } from 'preact/hooks';
import { rules } from '../workshop/model/benches';
import { whyNot } from '../workshop/pieces/why';
import { addLink, isLink, linkBody, linkTitle, parseStart, turnFor } from './link';
import { bench, refresh, summary, talks } from './openChat';

function LinkForm({ at, turn, done }: { at: number; turn: number; done: () => void }) {
  const { route } = useLocation();
  const kinds = rules.value?.kinds.filter((k) => isLink(k.format)) ?? [];
  const [picked, setPicked] = useState(kinds[0]?.name ?? '');
  const [address, setAddress] = useState('');
  const [title, setTitle] = useState('');
  const [startText, setStartText] = useState('');
  const [failed, setFailed] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const kind = kinds.find((k) => k.name === picked);
  const format = kind && isLink(kind.format) ? kind.format : null;
  const start = format === 'video' ? parseStart(startText) : 0;
  const ready = format !== null && address.trim() !== '' && start !== null;
  const typing = (set: (v: string) => void) => (e: { currentTarget: HTMLInputElement }) => {
    setFailed(null);
    set(e.currentTarget.value);
  };
  const submit = async (e: Event) => {
    e.preventDefault();
    if (busy || !ready || !kind) return;
    setBusy(true);
    const max = rules.value?.title_max_chars ?? 0;
    const got = await addLink(at, turn, { kind: kind.name, title: linkTitle(title, address, kind.label, max), body: linkBody(format, address, start) });
    if (!got.ok) {
      setFailed(whyNot(got.why));
      setBusy(false);
      return;
    }
    await refresh();
    done();
    if (got.piece !== null) route(`/chat/${summary.value?.id}#piece-${got.piece}`);
  };
  return (
    <form class="link-form" aria-label="Add a link" onSubmit={(e) => void submit(e)}>
      <div class="seg" role="group" aria-label="Kind">
        {kinds.map((k) => (
          <button key={k.name} type="button" aria-pressed={picked === k.name} onClick={() => { setFailed(null); setPicked(k.name); }}>{k.label}</button>
        ))}
      </div>
      <input autoFocus class="pedit-title" type="text" inputMode="url" autocomplete="off" value={address} placeholder="https://" aria-label="Address"
        aria-invalid={failed !== null} onInput={typing(setAddress)} />
      {failed && <p class="pedit-err" role="alert">{failed}</p>}
      <input class="pedit-title" value={title} maxLength={rules.value?.title_max_chars} placeholder="Title (optional)" aria-label="Title"
        onInput={typing(setTitle)} />
      {format === 'video' && (
        <input class="pedit-title" value={startText} placeholder="Starts at (1:30, or seconds)" aria-label="Starts at"
          aria-invalid={start === null} onInput={typing(setStartText)} />
      )}
      {start === null && <p class="pedit-err" role="alert">Starts at is seconds, or minutes:seconds.</p>}
      <div class="pedit-acts">
        <button class="btn sm primary" type="submit" disabled={busy || !ready}>Add</button>
        <button class="btn sm ghost" type="button" onClick={done}>Cancel</button>
      </div>
    </form>
  );
}

export function AddLink({ disabled }: { disabled: boolean }) {
  const [open, setOpen] = useState(false);
  const at = bench.value?.bench.id;
  const turn = turnFor(talks.value);
  if (at === undefined || turn === null || !rules.value?.kinds.some((k) => isLink(k.format))) return null;
  if (open) return <LinkForm at={at} turn={turn} done={() => setOpen(false)} />;
  return (
    <div class="pocket-attach">
      <button class="btn" type="button" disabled={disabled} onClick={() => setOpen(true)}>Add a link</button>
    </div>
  );
}
