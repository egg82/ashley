// Home's lanes from the board: what waits on the person with what she would like to do under it, and what she is doing
// now. Rows are the board's own
// (`board/BoardRow.tsx`), so what a row offers is the same here as on the board.
import { answered, withAnswered } from '../../../session/answers';
import { loadWork, work, workState } from '../../../session/work';
import { BoardRow } from '../board/BoardRow';
import { causeLine } from '../board/cause';
import { lanes } from '../board/lanes';

function Lane({ lane, title, link, empty, open }: { lane: string; title: string; link: string; empty: string; open: number | null }) {
  const items = withAnswered(work.value);
  const state = workState.value;
  const mine = lanes(items, [lane])[0];
  return (
    <section class="home-lane" data-lane={lane} aria-label={title}>
      <div class="home-lane-head">
        <h2>{title}{mine && <span class="b-count">{mine.items.filter((i) => !answered(i)).length}</span>}</h2>
        <a class="link" href="/board">{link} {'\u2192'}</a>
      </div>
      {mine ? (
        <ul class="b-rows">
          {mine.items.map((i) => <BoardRow key={`${i.kind}:${i.id}`} item={i} cause={causeLine(i, items)} open={open} />)}
        </ul>
      ) : state !== 'ready' && !items.length ? (
        <p class="b-quiet b-down">
          {state === 'loading' ? <span class="meta">Reading…</span> : (
            <>
              <span class="unk">couldn't read</span>
              <button class="btn sm ghost" type="button" onClick={() => void loadWork()}>Try again</button>
            </>
          )}
        </p>
      ) : <p class="meta b-quiet">{empty}</p>}
    </section>
  );
}

export function Lanes({ open }: { open: number | null }) {
  return (
    <div class="home-lanes">
      <div class="home-yours">
        <Lane lane="waiting" title="Waiting on you" link="Full board" empty="Nothing waits on you." open={open} />
        {lanes(withAnswered(work.value), ['would_like']).length > 0 && <Lane lane="would_like" title="Would like to" link="Full board" empty="" open={open} />}
      </div>
      <Lane lane="doing" title="She's doing now" link="Her board" empty="She isn't doing anything right now." open={open} />
    </div>
  );
}
