// What a turn made, drawn under it at the chat's width: each piece its `piece_ids` name, read from the chat's bench and shown
// through its kind's renderer (`workshop/pieces/renderers.tsx`), the same body the bench draws. A piece the bench no longer
// holds is left out. Each wears its version, can be opened large, edited as a new version, or continued from in the composer.
import { useState } from 'preact/hooks';
import type { BenchPiece } from '../../api/types';
import { rules } from '../workshop/model/benches';
import { Covered } from '../workshop/pieces/plan';
import { PieceBody } from '../workshop/pieces/renderers';
import { setSaved } from '../saved/saved';
import { isLarge, openLarge } from './Large';
import { bench, benchClosed, piecesById, refresh } from './openChat';
import { PieceFrame } from './PieceFrame';
import { PieceMenu } from './PieceMenu';
import { ResultControls } from './ResultControls';
import { editing } from './editing';
import { VersionEdit } from './VersionEdit';
import { VersionChips } from './VersionChips';
import { continueFrom, savedAs, takesEdit } from './versions';

export function SaveToggle({ bench: at, piece }: { bench: number; piece: BenchPiece }) {
  const [failed, setFailed] = useState(false);
  const under = savedAs(piece, new Set(bench.value?.saved.map((s) => s.piece_id)));
  const saved = under !== null;
  const toggle = async () => {
    const took = await setSaved(at, under ?? piece.id, !saved);
    setFailed(!took);
    if (took) await refresh();
  };
  return (
    <button class={`btn sm ${saved ? 'primary' : 'ghost'}`} type="button" aria-pressed={saved} title={failed ? `Couldn't ${saved ? 'unsave' : 'save'} it. Try again.` : undefined}
      onClick={() => void toggle()}>
      {failed ? 'Try again' : saved ? 'Saved' : 'Save'}
    </button>
  );
}

function Piece({ bench: at, piece }: { bench: number; piece: BenchPiece }) {
  const kind = rules.value?.kinds.find((k) => k.name === piece.kind);
  const edit = takesEdit(kind) ? () => { editing.value = piece.id; } : null;
  return (
    <PieceFrame piece={piece} kind={kind} chips={<VersionChips piece={piece} />}
      tools={<>
        <SaveToggle bench={at} piece={piece} />
        <button class="btn sm ghost chat-large-open" type="button" aria-label="Open large" title="Open large" onClick={() => openLarge(piece.id)}>
          <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path d="M2 6V2h4M10 2h4v4M14 10v4h-4M6 14H2v-4" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" /></svg>
        </button>
        <PieceMenu piece={piece} edit={edit} />
      </>}
      action={<button class="linkish" type="button" onClick={() => continueFrom(piece)}>{`Continue from v${piece.version_number}`}</button>}>
      {editing.value === piece.id ? <VersionEdit bench={at} piece={piece} kind={kind} /> : <Covered.Provider value={isLarge(piece.id)}><PieceBody bench={at} piece={piece} kind={kind} closed={benchClosed.value} reread={refresh} /></Covered.Provider>}
      {editing.value !== piece.id && <ResultControls bench={at} piece={piece} kind={kind} closed={benchClosed.value} reread={refresh} />}
    </PieceFrame>
  );
}

export function Results({ ids }: { ids: readonly number[] | undefined }) {
  const at = bench.value?.bench.id;
  if (!ids || at === undefined) return null;
  const found = ids.map((id) => piecesById.value.get(id)).filter((p): p is BenchPiece => p !== undefined);
  if (!found.length) return null;
  return <div class="chat-results">{found.map((p) => <Piece key={p.id} bench={at} piece={p} />)}</div>;
}
