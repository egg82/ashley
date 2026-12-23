// A checklist piece: its items by heading with a box to tick, done ones struck through and folded away, and a field to
// add one. A tick shows at once and is taken back, with why, when it isn't taken. A closed bench's list is read only.
import { signal } from '@preact/signals';
import { useState } from 'preact/hooks';
import { applyCommand } from '../../../api/benches';
import { ApiError } from '../../../api/client';
import type { BenchPiece, CommandRequest } from '../../../api/types';
import { unreachable } from '../model/benches';
import { countOf, doneNow, groupsOf, itemsOf, retryable, tick, type Answer, type Item, type Mark, type Why } from './checklist';
import { whyNot } from './why';

/** Outside the component, so a list shown twice (under its turn and large) agrees with itself. */
const marked = signal<ReadonlyMap<string, Mark>>(new Map());

function setMark(key: string, mark: Mark | undefined): void {
  const next = new Map(marked.value);
  if (mark) next.set(key, mark);
  else next.delete(key);
  marked.value = next;
}

/** Sends one command and reads the page back. */
async function answered(bench: number, command: CommandRequest, reread: () => Promise<void>): Promise<Answer> {
  try {
    const got = await applyCommand(bench, command);
    await reread();
    return 'reason' in got ? { why: got.reason } : { seq: got.seq };
  } catch (error) {
    if (error instanceof ApiError && error.status === 410) return { why: 'closed' };
    return { why: unreachable(error) ? 'unreachable' : 'failed' };
  }
}

interface RowProps {
  item: Item;
  done: boolean;
  mark: Mark | undefined;
  closed: boolean;
  press: (done: boolean) => void;
}

/** Keyboard focus stays in the list when a ticked row moves out from under it. */
function onward(box: HTMLInputElement): void {
  const row = box.closest('li');
  const near = row?.nextElementSibling ?? row?.previousElementSibling;
  if (box === document.activeElement) near?.querySelector('input')?.focus();
}

function Row({ item, done, mark, closed, press }: RowProps) {
  return (
    <li class={done ? 'ck-item done' : 'ck-item'}>
      <label>
        <input type="checkbox" checked={done} disabled={closed} onChange={(e) => { onward(e.currentTarget); press(e.currentTarget.checked); }} />
        <span class="ck-text">{item.text}</span>
        {item.quantity && <span class="ck-qty">{item.quantity}</span>}
      </label>
      {mark?.phase === 'refused' && (
        <p class="ck-refused" role="alert">
          <span>{whyNot(mark.why)}</span>
          {retryable(mark.why) && <button class="btn sm" type="button" onClick={() => press(mark.want)}>Try again</button>}
        </p>
      )}
    </li>
  );
}

function AddItem({ send }: { send: (text: string) => Promise<Why | null> }) {
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [why, setWhy] = useState<Why | null>(null);
  const add = async (e: Event) => {
    e.preventDefault();
    if (!text.trim() || busy) return;
    setBusy(true);
    setWhy(null);
    const refused = await send(text.trim());
    setBusy(false);
    setWhy(refused);
    if (refused === null) setText('');
  };
  return (
    <form class="ck-add" onSubmit={(e) => void add(e)}>
      <input type="text" value={text} maxLength={200} placeholder="Add an item" aria-label="Add an item" readOnly={busy} onInput={(e) => setText(e.currentTarget.value)} />
      <button class="btn sm" type="submit" disabled={busy || !text.trim()}>{busy ? 'Adding…' : 'Add'}</button>
      {why && <p class="ck-refused" role="alert">{whyNot(why)}</p>}
    </form>
  );
}

interface Props {
  bench: number;
  piece: BenchPiece;
  closed: boolean;
  /** Reads the page this is on back. */
  reread: () => Promise<void>;
}

export function ChecklistView({ bench, piece, closed, reread }: Props) {
  const items = itemsOf(piece.body);
  if (!items) return <div class="pbody plain"><p>{piece.body}</p></div>;
  const keyOf = (item: Item) => `${bench}:${piece.id}:${item.id}`;
  const markOf = (item: Item) => marked.value.get(keyOf(item));
  const isDone = (item: Item) => doneNow(item, markOf(item), piece.changed_by);
  const groups = groupsOf(items, isDone);
  const { done, total } = countOf(groups);
  const press = (item: Item) => (want: boolean) => {
    const key = keyOf(item);
    void tick({ get: () => marked.peek().get(key), set: (m) => setMark(key, m) }, want, piece.changed_by,
      (value) => answered(bench, { type: 'tick', piece_id: piece.id, item_id: item.id, done: value }, reread));
  };
  const row = (item: Item) => <Row key={item.id} item={item} done={isDone(item)} mark={markOf(item)} closed={closed} press={press(item)} />;
  const gone = [...marked.value].flatMap(([key, mark]) =>
    mark.phase === 'refused' && key.startsWith(`${bench}:${piece.id}:`) && !items.some((i) => keyOf(i) === key) ? [[key, mark.why] as const] : []);
  const add = async (text: string) => {
    const got = await answered(bench, { type: 'add_item', piece_id: piece.id, text }, reread);
    return 'why' in got ? got.why : null;
  };
  return (
    <div class="pbody checklist">
      <p class="ck-count" aria-live="polite">{total ? `${done} of ${total} done` : 'Nothing on it yet'}{closed && ' · Read only'}</p>
      {gone.map(([key, why]) => <p key={key} class="ck-refused" role="alert">{whyNot(why)}</p>)}
      {groups.map((group) => (
        <section key={group.name ?? ''} aria-label={group.name ?? piece.title}>
          {group.name !== null && <h4>{group.name}</h4>}
          {group.open.length > 0 && <ul>{group.open.map(row)}</ul>}
          {group.done.length > 0 && (
            <details open={group.done.some((i) => markOf(i)?.phase === 'refused') || undefined}>
              <summary>Done ({group.done.length})</summary>
              <ul>{group.done.map(row)}</ul>
            </details>
          )}
        </section>
      ))}
      {!closed && <AddItem send={add} />}
    </div>
  );
}
