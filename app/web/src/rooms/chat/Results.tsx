// What a turn made, drawn under it at the chat's width: each piece its `piece_ids` name, read from the chat's bench and shown
// through its kind's renderer (`workshop/pieces/renderers.tsx`), the same body the bench draws. A piece the bench no longer
// holds is left out.
import type { BenchPiece } from '../../api/types';
import { moment } from '../memory/facts';
import { rules } from '../workshop/model/benches';
import { glyphOf, PieceBody } from '../workshop/pieces/renderers';
import { bench, piecesById } from './openChat';

function Piece({ bench: at, piece }: { bench: number; piece: BenchPiece }) {
  const kind = rules.value?.kinds.find((k) => k.name === piece.kind);
  return (
    <section class="chat-piece" aria-label={piece.title}>
      <header class="chat-piece-head">
        <span class="chat-piece-glyph" aria-hidden="true">{glyphOf(kind)}</span>
        <b>{piece.title}</b>
        <span class="meta">{kind?.label ?? piece.kind}</span>
        <a class="link" href={`/workshop/${at}`}>On the bench</a>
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
  return <div class="chat-results">{found.map((p) => <Piece key={p.id} bench={at} piece={p} />)}</div>;
}
