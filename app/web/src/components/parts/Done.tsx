// What she did lately that anyone here may read: the person's board row with its state alone, no button and no link. A
// record that cannot be read and one with nothing in it are different things.
import { UNDONE } from '../../rooms/her/board/offers';
import { RowWhen } from '../../rooms/her/board/RowWhen';
import type { DoneSource } from './sources';

/** The person's board's words, but no one is addressed: whoever passes reads this screen. */
const SAID = { ...UNDONE, waiting_on_you: 'Undo waits on a yes' };

function Rows({ read }: { read: DoneSource['done']['value'] }) {
  if (read === undefined) return <span class="meta">Reading…</span>;
  if (read === null) return <span class="unk">can’t be read</span>;
  if (!read.length) return <span class="k-none">Nothing done lately</span>;
  return (
    <ul class="b-rows">
      {read.map((row) => (
        <li key={row.id} class={`b-row${row.undone_how === 'undone' ? ' undone' : ''}`}>
          <span class="b-title">{row.summary}</span>
          <RowWhen at={row.at} how={row.undone_how} word={row.undone_how && (SAID[row.undone_how] ?? null)} />
        </li>
      ))}
    </ul>
  );
}

export function Done({ source }: { source: DoneSource }) {
  return (
    <section class="k-lately" aria-label="Done lately">
      <h2 class="label">Done lately</h2>
      <Rows read={source.done.value} />
    </section>
  );
}
