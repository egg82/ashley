// What a turn made, drawn under it at the chat's width: each piece its `piece_ids` name, read from the chat's bench and shown
// through its kind's renderer (`workshop/pieces/renderers.tsx`), the same body the bench draws. A piece the bench no longer
// holds is left out. Each wears its version, can be opened large, edited as a new version, or continued from in the composer.
import { useState } from 'preact/hooks';
import type { BenchPiece } from '../../api/types';
import { moment } from '../memory/facts';
import { rules } from '../workshop/model/benches';
import { glyphOf, PieceBody } from '../workshop/pieces/renderers';
import { setSaved } from '../saved/saved';
import { openLarge } from './Large';
import { bench, piecesById, refresh } from './openChat';
import { PieceMenu } from './PieceMenu';
import { editing, VersionEdit } from './VersionEdit';
import { VersionChips } from './VersionChips';
import { continueFrom, takesEdit } from './versions';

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
  const edit = takesEdit(kind) ? () => { editing.value = piece.id; } : null;
  return (
    <section class="chat-piece" id={`piece-${piece.id}`} aria-label={piece.title} tabIndex={-1}>
      <header class="chat-piece-head">
        <span class="chat-piece-glyph" aria-hidden="true">{glyphOf(kind)}</span>
        <b>{piece.title}</b>
        <VersionChips piece={piece} />
        <span class="chat-piece-tools">
          <SaveToggle bench={at} piece={piece} saved={saved} />
          <button class="btn sm ghost chat-large-open" type="button" aria-label="Open large" title="Open large" onClick={() => openLarge(piece.id)}>
            <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path d="M2 6V2h4M10 2h4v4M14 10v4h-4M6 14H2v-4" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" /></svg>
          </button>
          <PieceMenu bench={at} edit={edit} />
        </span>
      </header>
      {editing.value === piece.id ? <VersionEdit bench={at} piece={piece} kind={kind} /> : <PieceBody bench={at} piece={piece} kind={kind} />}
      <footer class="meta chat-piece-foot">
        <span>{kind?.label ?? piece.kind} · {piece.changed_author === 'ashley' ? 'Ashley' : 'You'} · {moment(piece.changed_at)}</span>
        <button class="linkish" type="button" onClick={() => continueFrom(piece)}>{`Continue from v${piece.version_number}`}</button>
      </footer>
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
