// The person card's kind filter: "all" and one chip per kind she holds facts of, each counted.
import type { FactKind, MemoryFact } from '../../api/types';
import { kindsOf } from './personView';

export function KindChips({ facts, kind, onPick }: { facts: readonly MemoryFact[]; kind: FactKind | null; onPick: (k: FactKind | null) => void }) {
  const chip = (label: string, k: FactKind | null) => (
    <button key={label} type="button" class="pchip" aria-pressed={kind === k} onClick={() => onPick(k)}>{label}</button>
  );
  return (
    <div class="pchips" role="group" aria-label="Filter by kind">
      {chip(`all ${facts.length}`, null)}
      {kindsOf(facts).map(({ kind: k, count }) => chip(`${k} ${count}`, k))}
    </div>
  );
}
