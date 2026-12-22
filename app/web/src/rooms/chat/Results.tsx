// What a turn made, drawn under it at the chat's width: each piece its `piece_ids` name, read from the chat's bench and shown
// through its kind's renderer (`workshop/pieces/renderers.tsx`), the same body the bench draws. A piece the bench no longer
// holds is left out.
import { useState } from 'preact/hooks';
import type { BenchPiece } from '../../api/types';
import { moment } from '../memory/facts';
import { rules } from '../workshop/model/benches';
import { glyphOf, PieceBody } from '../workshop/pieces/renderers';
import { setSaved } from '../saved/saved';
import { bench, piecesById, refresh } from './openChat';

export function SaveToggle({ bench: at, piece, saved }: { bench: number; piece: BenchPiece; saved: boolean }) {
  const [failed, setFailed] = useState(false);
  const toggle = async () => {
    const took = await setSaved(at, piece.id, !saved);
    setFailed(!took);
    if (took) await refresh();
  };
  return (
    <button class={`btn sm ${saved ? 'primary' : 'ghost'}`} type="button" aria-pressed={saved} title={failed ? "Didn't take. Try again." : undefined}
      onClick={() => void toggle()}>
      {failed ? 'Try again' : saved ? 'Saved' : 'Save'}
    </button>
  );
}

function Piece({ bench: at, piece, saved }: { bench: number; piece: BenchPiece; saved: boolean }) {
  const kind = rules.value?.kinds.find((k) => k.name === piece.kind);
  return (
    <section class="chat-piece" id={`piece-${piece.id}`} aria-label={piece.title}>
      <header class="chat-piece-head">
        <span class="chat-piece-glyph" aria-hidden="true">{glyphOf(kind)}</span>
        <b>{piece.title}</b>
        <span class="meta">{kind?.label ?? piece.kind}</span>
        <span class="chat-piece-tools">
          <SaveToggle bench={at} piece={piece} saved={saved} />
          <a class="link" href={`/workshop/${at}`}>On the bench</a>
        </span>
      </header>
      <PieceBody bench={at} piece={piece} kind={kind} />
      <footer class="meta chat-piece-foot">{piece.changed_author === 'ashley' ? 'Ashley' : 'You'} · {moment(piece.changed_at)}</footer>
    </section>
  );
}

export function Results({ ids }: { ids: readonly number[] | undefined }) {
  const at = bench.value?.bench.id;
  if (!ids || at === undefined) return null;
  const found = ids.map((id) => piecesById.value.get(id)).filter((p): p is BenchPiece => p !== undefined);
  if (!found.length) return null;
  const saved = new Set(bench.value?.saved.map((s) => s.piece_id));
  return <div class="chat-results">{found.map((p) => <Piece key={p.id} bench={at} piece={p} saved={saved.has(p.id)} />)}</div>;
}
