// The detail under her reply, closed to one line the person opens: the pictures she looked at, the note of what ran
// and, once the talk has moved on, where she searched and which figures nothing measured. Native <details>, so it opens from the keyboard. Cards that wait on a decision are not in it.
import type { ChatLook, SearchedSource, WireReceipts } from '../../api/types';
import { foldLine, foldOf } from './fold.ts';
import { LookDetails } from './LookDetails';
import { Done } from './Receipts';
import { Trail } from './Trail';
import { Unmeasured } from './Unmeasured';

export function Fold({ receipts, looks, searched, unmeasured }: {
  receipts: WireReceipts | null | undefined; looks: readonly ChatLook[] | undefined; searched: readonly SearchedSource[] | undefined;
  unmeasured: readonly string[] | undefined;
}) {
  const folded = foldOf(receipts, looks, searched, unmeasured);
  if (folded === null) return null;
  return (
    <details class="run fold">
      <summary>{foldLine(folded)}</summary>
      {receipts && <Done receipts={receipts} />}
      {searched && <Trail searched={searched} />}
      {unmeasured && <Unmeasured figures={unmeasured} />}
      {looks?.map((l) => <LookDetails key={l.id} look={l} />)}
    </details>
  );
}
