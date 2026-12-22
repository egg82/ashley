// The right Saved panel: what the person kept, the newest save first, each a `SavedRow`. In a chat it lists that chat's bench's saves,
// on a project that project's, anywhere else every save. It takes no width while it has none; it folds to an edge, and on a
// phone it is a sheet the chat's menu opens.
import { useLocation } from 'preact-iso';
import { useEffect } from 'preact/hooks';
import { refresh, summary } from '../../rooms/chat/openChat';
import { folded, kept, read, sheet, watchKept, type Kept } from '../../rooms/saved/saved';
import { chatOf } from '../rooms';
import { SavedRow } from './SavedRow';

/** The saves as rows; on a project's page they are the page's own, so the panel stays away there, and `anchored` rows are
 * `#piece-<id>` of the version they show. */
export function SavedList({ rows, here, off, anchored }: { rows: readonly Kept[]; here: boolean; off: () => void; anchored?: boolean }) {
  return (
    <ul class="saved-list" id="saved-list">
      {rows.map((k) => <SavedRow key={k.save.id} k={k} here={here} off={off} anchor={anchored ? `piece-${k.save.newest_id}` : undefined} />)}
    </ul>
  );
}

export function SavedPanel() {
  const { path } = useLocation();
  const chat = chatOf(path);
  const own = chat !== null && summary.value?.id === chat ? (summary.value.bench_id ?? 'none') : 'none';
  const at = chat === null ? null : own;
  useEffect(() => (chat === null ? undefined : watchKept(at)), [at, chat]);
  const rows = kept.value;
  const open = sheet.value;
  useEffect(() => { sheet.value = false; }, [path]);
  if (chat === null || (!rows.length && !open)) return null;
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
          ? <SavedList rows={rows} here={chat !== null} off={off} />
          : <p class="saved-none meta">{read.value ? 'Save a result to keep its latest version here.' : 'Reading…'}</p>
      )}
    </aside>
    </>
  );
}
