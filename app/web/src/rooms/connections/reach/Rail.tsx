// The summary at the top of the room: what is asking for a person and, on a wide screen, a link to each group.
import { reduced } from '../../../shell/motion';
import type { Standing } from './standing.ts';

export interface Jump {
  id: string;
  title: string;
}

function go(id: string): void {
  document.getElementById(id)?.scrollIntoView({ behavior: reduced() ? 'auto' : 'smooth', block: 'start' });
}

export function Rail({ standing, jumps }: { standing: Standing; jumps: readonly Jump[] }) {
  return (
    <div class="rr-summary">
      <p class="rr-lede" role="status"><b>{standing.strong}</b> {standing.rest && <i>{standing.rest}</i>}</p>
      {jumps.length > 0 && (
        <nav aria-label="Groups">
          {jumps.map((j) => <button key={j.id} type="button" class="rr-jump" onClick={() => go(j.id)}>{j.title}</button>)}
        </nav>
      )}
    </div>
  );
}
