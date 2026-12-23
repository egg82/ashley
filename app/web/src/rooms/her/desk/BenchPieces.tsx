// A bench's pieces under its row on the Pocket's board, one tap to open a piece on its own (`OnePiece.tsx`). Read when
// opened, from the bench's own read: there is no lighter one.
import { useState } from 'preact/hooks';
import { getBench } from '../../../api/benches';
import type { BenchPiece } from '../../../api/types';
import { loadRules, rules } from '../../workshop/model/benches';
import { KindIcon } from '../../workshop/pieces/KindIcon';

type Read = { state: 'closed' } | { state: 'loading' } | { state: 'failed' } | { state: 'ready'; pieces: readonly BenchPiece[] };

export function BenchPieces({ bench, look }: { bench: number; look: (piece: number) => void }) {
  const [read, setRead] = useState<Read>({ state: 'closed' });
  const toggle = async () => {
    if (read.state !== 'closed') return setRead({ state: 'closed' });
    setRead({ state: 'loading' });
    void loadRules();
    try {
      setRead({ state: 'ready', pieces: (await getBench(bench)).pieces });
    } catch {
      setRead({ state: 'failed' });
    }
  };
  const kinds = new Map(rules.value?.kinds.map((k) => [k.name, k]));
  return (
    <div class="b-pieces">
      <button class="btn sm ghost" type="button" aria-expanded={read.state !== 'closed'} onClick={() => void toggle()}>
        {read.state === 'closed' ? 'Pieces' : 'Hide pieces'}
      </button>
      {read.state === 'loading' && <p class="meta">Reading…</p>}
      {read.state === 'failed' && <p class="meta" role="alert"><span class="unk">couldn't read this project</span></p>}
      {read.state === 'ready' && !read.pieces.length && <p class="meta">Nothing on it yet.</p>}
      {read.state === 'ready' && read.pieces.length > 0 && (
        <ul class="b-piece-list">
          {read.pieces.map((p) => (
            <li key={p.id}>
              <button class="btn ghost b-piece" type="button" onClick={() => look(p.id)}>
                <span class="ptype"><KindIcon kind={kinds.get(p.kind)} /></span><span class="b-piece-t">{p.title}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
