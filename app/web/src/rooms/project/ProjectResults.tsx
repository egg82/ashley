// A project's Results: a tile for each thing on it (`results.ts`), and the one pressed shown large over the page, where it can be
// run, approved, downloaded or archived.
import { useState } from 'preact/hooks';
import type { BenchDetail, BenchPiece } from '../../api/types';
import { LargeView } from '../chat/Large';
import { offersFor } from '../chat/offers';
import { act } from '../chat/pieceActs';
import { moment } from '../memory/facts';
import { SavedThumb } from '../saved/SavedThumb';
import { thumbOf } from '../saved/thumb';
import { refresh } from '../workshop/model/bench';
import { rules } from '../workshop/model/benches';
import { newestResults } from './results';
import { Plan } from '../workshop/pieces/plan';

function Tile({ piece, saved, open }: { piece: BenchPiece; saved: boolean; open: () => void }) {
  const kind = rules.value?.kinds.find((k) => k.name === piece.kind);
  const version = piece.version_number > 1 ? ` · v${piece.version_number}` : '';
  // a saved one's row under Saved is what `#piece-<id>` names
  return (
    <li id={saved ? undefined : `piece-${piece.id}`}>
      <button class="saved-open pj-result" type="button" onClick={open}>
        <SavedThumb thumb={thumbOf(piece, kind)} kind={kind} />
        <b>{piece.title}</b>
        <small>{`${kind?.label ?? piece.kind}${version} · ${piece.changed_author === 'ashley' ? 'Ashley' : 'You'} · ${moment(piece.changed_at)}`}</small>
      </button>
    </li>
  );
}

/** The tiles; `open` shows a piece large. */
export function ProjectResults({ bench, open }: { bench: BenchDetail; open: (piece: number) => void }) {
  const rows = newestResults(bench.pieces);
  const saved = new Set(bench.saved.map((s) => s.newest_id));
  if (!rows.length) return <p class="pj-none meta">Nothing here yet. What she makes and what you add is listed here.</p>;
  return <ul class="pj-results">{rows.map((p) => <Tile key={p.id} piece={p} saved={saved.has(p.id)} open={() => open(p.id)} />)}</ul>;
}

/** Which piece is shown large, by id, and how to show another or none. */
export function useLarge(): { at: number | null; open: (piece: number) => void; close: () => void; from: Element | null } {
  const [shown, setShown] = useState<{ id: number; from: Element | null } | null>(null);
  return { at: shown?.id ?? null, from: shown?.from ?? null, open: (id) => setShown((was) => ({ id, from: was?.from ?? document.activeElement })), close: () => setShown(null) };
}

/** Piece `at` large over the page; nothing once the project no longer holds it. */
export function ProjectLarge({ bench, at, from, open, close }: { bench: BenchDetail; at: number | null; from: Element | null; open: (piece: number) => void; close: () => void }) {
  const piece = bench.pieces.find((p) => p.id === at);
  if (!piece) return null;
  const offers = offersFor(piece, bench, false);
  const archive = () => { close(); void act(bench.bench.id, { type: 'archive', piece_id: piece.id }, `Archived ${piece.title}`, refresh); };
  const plan = {
    find: (id: number) => {
      const live = bench.pieces.find((p) => p.id === id);
      const held = live ?? bench.shelf.find((p) => p.id === id);
      return held && { title: held.title, go: live && (() => open(id)) };
    },
  };
  return (
    <Plan.Provider value={plan}>
      <LargeView piece={piece} bench={bench.bench.id} closed={bench.bench.closed_at !== null} reread={refresh} from={from} close={close}
        tools={<>
          {offers.download && <a class="btn sm" href={offers.download.url} download={offers.download.name}>Download</a>}
          {offers.archive && <button class="btn sm ghost" type="button" onClick={archive}>Archive</button>}
        </>} />
    </Plan.Provider>
  );
}
