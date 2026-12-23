// A checklist as a tile previews it: its first open items and how many are done.
import { countOf, groupsOf, itemsOf } from './checklist';

const SHOWN = 3;

/** Null when there is nothing on the list to preview. */
export function ChecklistThumb({ body }: { body: string }) {
  const groups = groupsOf(itemsOf(body) ?? [], (i) => i.done);
  const { done, total } = countOf(groups);
  if (!total) return null;
  const open = groups.flatMap((g) => g.open);
  return (
    <div class="ck-thumb">
      {open.slice(0, SHOWN).map((i) => <span key={i.id}>{i.text}</span>)}
      <small>{open.length ? `${done} of ${total} done` : `All ${total} done`}</small>
    </div>
  );
}
