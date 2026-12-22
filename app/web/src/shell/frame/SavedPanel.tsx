// The right Saved panel: what the person kept, the newest save first, each as its newest version's title and kind and
// opening at that version in its chat (the bench's page when no chat is on it). In a chat it lists that chat's bench's saves,
// on a project that project's, anywhere else every save. It takes no width while it has none; it folds to an edge, and on a
// phone it is a sheet the chat's menu opens.
import { useLocation } from 'preact-iso';
import { useEffect } from 'preact/hooks';
import { refresh, summary } from '../../rooms/chat/openChat';
import { folded, kept, openAt, read, setSaved, sheet, watchKept, type Kept } from '../../rooms/saved/saved';
import { benchOf, chatOf } from '../rooms';

function Row({ k, here, off }: { k: Kept; here: boolean; off: () => void }) {
  const unsave = async () => {
    if (await setSaved(k.save.bench_id, k.save.piece_id, false) && here) void refresh();
  };
  return (
    <li class="saved-row">
      <a class="saved-open" href={openAt(k)} onClick={off}>
        <b>{k.title}</b>
        <small>{k.kind} · {k.newer ? 'Newest version' : 'Latest'}</small>
      </a>
      <button class="btn sm ghost" type="button" aria-label={`Unsave ${k.title}`} onClick={() => void unsave()}>Unsave</button>
    </li>
  );
}

export function SavedPanel() {
  const { path } = useLocation();
  const chat = chatOf(path);
  const own = chat !== null && summary.value?.id === chat ? (summary.value.bench_id ?? 'none') : 'none';
  const at = chat === null ? benchOf(path) : own;
  useEffect(() => watchKept(at), [at]);
  const rows = kept.value;
  const open = sheet.value;
  useEffect(() => { sheet.value = false; }, [path]);
  if (!rows.length && !open) return null;
  const off = () => { sheet.value = false; };
  const hidden = folded.value && !open;
  return (
    <>
    {open && <div class="shade" aria-hidden="true" onClick={off} />}
    <aside class={`saved-panel${open ? ' open' : ''}${hidden ? ' folded' : ''}`} id="saved" aria-label="Saved">
      <header class="saved-head">
        {!hidden && <h2>Saved</h2>}
        <button class="btn sm ghost saved-fold" type="button" aria-expanded={!hidden} aria-controls="saved-list"
          onClick={() => (open ? off() : (folded.value = !folded.value))}>
          {open ? 'Close' : hidden ? `Saved (${rows.length})` : 'Hide'}
        </button>
      </header>
      {!hidden && (
        rows.length
          ? <ul class="saved-list" id="saved-list">{rows.map((k) => <Row key={k.save.id} k={k} here={chat !== null} off={off} />)}</ul>
          : <p class="saved-none meta">{read.value ? 'Save a result to keep its latest version here.' : 'Reading…'}</p>
      )}
    </aside>
    </>
  );
}
