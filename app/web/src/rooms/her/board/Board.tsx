// The board: the person's work from `GET /api/work` in lanes, what waits on them first. It replaces the old work list;
// the list is read by `session/work.ts`, on the same cues.
import type { ComponentChildren } from 'preact';
import { useState } from 'preact/hooks';
import type { WorkItem } from '../../../api/types';
import { loadWork, work, workState } from '../../../session/work';
import { waiting } from '../workRows';
import { answered, withAnswered } from '../../../session/answers';
import { BoardRow, type OpenPart } from './BoardRow';
import { causeLine } from './cause';
import { columns } from './columns';
import { lanes, type Lane } from './lanes';
import { NewReminder } from './ReminderForms';

function AddReminder() {
  const [open, setOpen] = useState(false);
  return open ? <NewReminder onDone={() => setOpen(false)} /> : (
    <p class="b-add"><button class="btn sm" type="button" onClick={() => setOpen(true)}>Add a reminder</button></p>
  );
}

type Draw = { items: readonly WorkItem[]; open: number | null; extra?: (item: WorkItem) => ComponentChildren; openPart?: OpenPart };

function LaneView({ l, counted, draw }: { l: Lane; counted: boolean; draw: Draw }) {
  return (
    <section class="b-lane" data-lane={l.lane} data-tiles={l.tiles ? '' : undefined} aria-label={l.name} tabIndex={-1}>
      <h2 class="label b-lh">{l.name}{counted && <> <span class="b-count">· {l.items.filter((i) => !answered(i)).length}</span></>}</h2>
      <ul class="b-rows">
        {l.items.map((i) => (
          <BoardRow key={`${i.kind}:${i.id}`} item={i} cause={causeLine(i, draw.items)} open={draw.open} extra={draw.extra?.(i)} openPart={draw.openPart} tile={l.tiles} />
        ))}
      </ul>
    </section>
  );
}

/** `only` limits the board to those lanes; without it every lane shows. `extra` draws more under a row; `openPart` opens
 * a row's part elsewhere than under it. `page` lays it out as the board page's two columns (`columns.ts`), `short` being
 * its short list. */
export function Board({ open, only, extra, openPart, page }: { open: number | null; only?: readonly string[]; extra?: (item: WorkItem) => ComponentChildren; openPart?: OpenPart; page?: { short: boolean } }) {
  const state = workState.value;
  const items = withAnswered(work.value);
  if (state === 'loading' && !items.length) return <p class="meta b-quiet">Reading…</p>;
  if (state !== 'ready' && !items.length) {
    return (
      <p class="b-quiet b-down" role="alert">
        <span class="unk">couldn't read</span>
        <button class="btn sm ghost" type="button" onClick={() => void loadWork()}>Try again</button>
      </p>
    );
  }
  if (!items.length) return <div class="board"><p class="meta b-quiet">Nothing open.</p>{!page && <AddReminder />}</div>;
  const draw: Draw = { items, open, extra, openPart };
  const stale = (state === 'unreachable' || state === 'failed') && <p class="meta b-stale" role="status">Couldn't reload the board. This is how it last looked.</p>;
  if (page) {
    const cols = columns(items, page.short);
    return (
      <div class="board board-cols">
        {stale}
        <div class="b-col">{cols.left.map((l) => <LaneView key={l.lane} l={l} counted={false} draw={draw} />)}</div>
        <div class="b-col">{cols.right.map((l) => <LaneView key={l.lane} l={l} counted={false} draw={draw} />)}</div>
      </div>
    );
  }
  return (
    <div class="board">
      {stale}
      {lanes(items, only).map((l) => <LaneView key={l.lane} l={l} counted draw={draw} />)}
      <AddReminder />
    </div>
  );
}

/** The board folded to one line: how many wait on the person, or null while it cannot be read. */
export function boardSummary(): string | null {
  const items = work.value;
  if (workState.value !== 'ready' && !items.length) return null;
  const n = waiting(items);
  return n ? `${n} waiting` : `${items.length} open`;
}
