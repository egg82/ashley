// The line under a board row's title: when it last moved and how a taken Undo stands.
import { moment } from '../../memory/facts';

export function RowWhen({ lead, at, how, word }: { lead?: string; at: string; how?: string | null; word: string | null }) {
  return (
    <div class="meta b-sub">
      {lead}{moment(at)}
      {word && <span class={`b-undone ${how ?? ''}`}> · {word}</span>}
    </div>
  );
}
