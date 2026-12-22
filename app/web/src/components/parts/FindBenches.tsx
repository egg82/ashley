// The benches Find lists for an empty box or "benches": every bench, the most recently opened first, the closed ones under
// their own heading with Reopen. Pure: the part holds what was read and what a press did.
import type { BenchSummary } from '../../api/types';
import { day, type BenchRows } from './findView';

export interface FindBenchesProps {
  /** null when they could not be read, undefined before they are. */
  benches: BenchRows | null | undefined;
  onOpen: (id: number) => void;
  onReopen: (id: number) => void;
  /** The bench whose last Reopen did not go through. */
  failed: number | null;
}

function pieces(n: number): string {
  return n === 1 ? '1 piece' : n ? `${n} pieces` : 'no pieces';
}

// Called as a function, not drawn as a component, so the part stays plain markup.
function row(bench: BenchSummary, onOpen: (id: number) => void, reopen?: { go: (id: number) => void; failed: boolean }) {
  const when = bench.closed_at ? `closed ${day(bench.closed_at, null)}` : `opened ${day(bench.opened_at, null)}`;
  return (
    <li key={bench.id} class="k-find-bench">
      <button class="k-find-record" type="button" onClick={() => onOpen(bench.id)}>
        <span class="k-find-title">{bench.title}</span>
        <span class="meta">{pieces(bench.piece_count)} · {when}</span>
      </button>
      {reopen && <button class="btn sm" type="button" onClick={() => reopen.go(bench.id)}>Reopen</button>}
      {reopen?.failed && <span class="meta" role="alert">Didn't reopen. Try again.</span>}
    </li>
  );
}

export function FindBenches({ benches, onOpen, onReopen, failed }: FindBenchesProps) {
  if (benches === undefined) return <p class="meta">Reading…</p>;
  if (benches === null) return <p class="k-find-down" role="alert"><span class="unk">unknown</span> Couldn't read the projects.</p>;
  const { open, closed } = benches;
  return (
    <div class="k-find-results">
      <section aria-label="Projects">
        <h3 class="label">Projects</h3>
        {open.length ? (
          <ul class="k-find-list">{open.map((b) => row(b, onOpen))}</ul>
        ) : (
          <p class="meta">{closed.length ? 'No project is open.' : 'No project yet. Ask her for one.'}</p>
        )}
      </section>
      {closed.length > 0 && (
        <section aria-label="Closed projects">
          <h3 class="label">Closed projects</h3>
          <ul class="k-find-list">
            {closed.map((b) => row(b, onOpen, { go: onReopen, failed: failed === b.id }))}
          </ul>
        </section>
      )}
    </div>
  );
}
