// The detail under her reply, closed to one line the person opens: the pictures she looked at, the note of what ran
// and, once the talk has moved on, where she searched. Native <details>, so it opens from the keyboard. Cards that wait on a decision are not in it.
import type { ChatLook, SearchedSource, WireReceipts } from '../../api/types';
import { foldLine, foldOf } from './fold.ts';
import { LookDetails } from './LookDetails';
import { Done } from './Receipts';
import { Trail } from './Trail';

export function Fold({ receipts, looks, searched }: {
  receipts: WireReceipts | null | undefined; looks: readonly ChatLook[] | undefined; searched: readonly SearchedSource[] | undefined;
}) {
  const folded = foldOf(receipts, looks, searched);
  if (folded === null) return null;
  return (
    <details class="run fold">
      <summary>{foldLine(folded)}</summary>
      {receipts && <Done receipts={receipts} />}
      {searched && <Trail searched={searched} />}
      {looks?.map((l) => <LookDetails key={l.id} look={l} />)}
    </details>
  );
}
