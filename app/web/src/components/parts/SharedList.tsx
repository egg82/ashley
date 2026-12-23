// The household's picked to-do list: its open items as plain text, with nothing to press.
import { listView, type ListRead, type ListView } from './listView';
import type { ListSource } from './sources';

function Body({ view }: { view: ListView }) {
  if (view.state === 'reading') return <span class="meta">Reading…</span>;
  if (view.state === 'unknown') return <span class="unk">can’t be read</span>;
  if (view.state === 'not_picked') return <span class="k-none">No list picked</span>;
  if (view.state === 'not_connected') return <span class="unk">not connected</span>;
  if (view.state === 'empty') return <span class="k-none">Nothing on it</span>;
  return (
    <>
      <ul class="k-events">
        {view.rows.map((row, i) => (
          <li key={i}><span class="k-item">{row}</span></li>
        ))}
      </ul>
      {view.total > 1 && <span class="meta">{`${view.total} in all`}</span>}
    </>
  );
}

export function SharedList({ read }: { read: ListRead | null | undefined }) {
  const view = listView(read);
  return (
    <section class="k-shared" aria-label="Shared list">
      <h2 class="label">{'title' in view ? view.title : 'Shared list'}</h2>
      <Body view={view} />
    </section>
  );
}

export function SharedListPart({ source }: { source: ListSource }) {
  return <SharedList read={source.list.value} />;
}
