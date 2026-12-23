// A result as drawn in one column: its icon, title and version, its body, and who changed it when. The chat view
// (`Results.tsx`) gives it its tools and its footer action; the look page (`workshop/look/LookPage.tsx`) gives neither.
import type { ComponentChildren } from 'preact';
import type { BenchPiece, PieceKind } from '../../api/types';
import { moment } from '../memory/facts';
import { KindIcon } from '../workshop/pieces/KindIcon';

/** A version chip: "v2", followed by where it came from when the caller says. */
export function VersionChip({ number, from }: { number: number; from: ComponentChildren }) {
  return <span class="vchip">{`v${number}`}{from && <>{', '}{from}</>}</span>;
}

export function PieceFrame({ piece, kind, chips, tools, action, children }: {
  piece: BenchPiece;
  kind: PieceKind | undefined;
  chips: ComponentChildren;
  tools?: ComponentChildren;
  action?: ComponentChildren;
  children: ComponentChildren;
}) {
  return (
    <section class="chat-piece" id={`piece-${piece.id}`} aria-label={piece.title} tabIndex={-1}>
      <header class="chat-piece-head">
        <span class="chat-piece-glyph" aria-hidden="true"><KindIcon kind={kind} /></span>
        <b>{piece.title}</b>
        {chips}
        {tools && <span class="chat-piece-tools">{tools}</span>}
      </header>
      {children}
      <footer class="meta chat-piece-foot">
        <span>{kind?.label ?? piece.kind} · {piece.changed_author === 'ashley' ? 'Ashley' : 'You'} · {moment(piece.changed_at)}</span>
        {action}
      </footer>
    </section>
  );
}
