// The ⋯ on a result's header: the changes a person makes to it (a new version, archive or restore, remove, move earlier,
// links), its file, and what she said about it. Each change is a command on the chat's bench, said in a toast with Undo.
import { useEffect, useRef, useState } from 'preact/hooks';
import type { BenchDetail, BenchPiece, CommandRequest } from '../../api/types';
import { LineText } from '../her/Markdown';
import { rules } from '../workshop/model/benches';
import { bench as open, piecesById, refresh, talks } from './openChat';
import { act } from './pieceActs';
import { linesAbout, offersFor, type Offers } from './offers';
import { showPiece } from './versions';

type Send = (command: CommandRequest, done: string) => void;

/** Picks a kind of link and another piece, and lists the links this piece has, each with Unlink. */
function Links({ piece, offers, send }: { piece: BenchPiece; offers: Offers; send: Send }) {
  const kinds = rules.value?.link_kinds ?? [];
  const [kind, setKind] = useState(kinds[0]?.name ?? '');
  const [to, setTo] = useState(offers.targets[0]?.id ?? 0);
  const title = (id: number) => piecesById.value.get(id)?.title ?? '';
  const label = (name: string) => kinds.find((k) => k.name === name)?.label ?? name;
  return (
    <div class="piece-links" role="group" aria-label={`Link ${piece.title}`}>
      <label><span class="meta">This result is</span>
        <select value={kind} onChange={(e) => setKind(e.currentTarget.value)}>
          {kinds.map((k) => <option key={k.name} value={k.name}>{k.label}</option>)}
        </select>
      </label>
      <label><span class="meta">Result</span>
        <select value={to} onChange={(e) => setTo(Number(e.currentTarget.value))}>
          {offers.targets.map((p) => <option key={p.id} value={p.id}>{p.version_number > 1 ? `${p.title} (v${p.version_number})` : p.title}</option>)}
        </select>
      </label>
      <button class="btn sm primary" type="button" onClick={() => send({ type: 'link', from_id: piece.id, kind, to_id: to }, `Linked ${piece.title}`)}>Link</button>
      {offers.links.map((l) => (
        <div class="piece-link" key={`${l.from_id}:${l.kind}:${l.to_id}`}>
          <span class="meta">{`${title(l.from_id)} · ${label(l.kind)} · ${title(l.to_id)}`}</span>
          <button class="btn sm ghost" type="button" onClick={() => send({ type: 'unlink', ...l }, `Unlinked ${piece.title}`)}>Unlink</button>
        </div>
      ))}
    </div>
  );
}

function About({ piece, shut }: { piece: BenchPiece; shut: () => void }) {
  const lines = linesAbout(piece, piecesById.value, talks.value);
  if (!lines.length) return null;
  return (
    <details class="piece-about">
      <summary class="btn sm ghost">What Ashley said about this result</summary>
      {lines.map((l) => (
        <div class="piece-said" key={l.piece.id}>
          <button class="linkish" type="button" onClick={() => { shut(); showPiece(l.piece.id); }}>{`v${l.piece.version_number}`}</button>
          <LineText hers text={l.text} />
        </div>
      ))}
    </details>
  );
}

/** Remove, which asks once before it sends. */
export function Removal({ asking, ask, keep, remove }: { asking: boolean; ask: () => void; keep: () => void; remove: () => void }) {
  if (!asking) return <button class="btn sm ghost" type="button" onClick={ask}>Remove</button>;
  return (
    <span class="chat-ask" role="group" aria-label="Remove this result">
      <span class="meta">It leaves the chat and the project.</span>
      <button class="btn sm" type="button" onClick={remove}>Remove it</button>
      <button class="btn sm ghost" type="button" onClick={keep}>Keep it</button>
    </span>
  );
}

function Items({ at, piece, edit, offers, shut }: { at: BenchDetail; piece: BenchPiece; edit: (() => void) | null; offers: Offers; shut: () => void }) {
  const [asking, setAsking] = useState<'remove' | 'link' | null>(null);
  const send: Send = (command, done) => {
    shut();
    void act(at.bench.id, command, done, refresh);
  };
  const on = { piece_id: piece.id };
  const item = (name: string, run: () => void) => <button class="btn sm ghost" type="button" onClick={run}>{name}</button>;
  return (
    <div class="chat-pop">
      {offers.edit && edit && item('Edit as a new version', () => { edit(); shut(); })}
      {offers.archive && item('Archive', () => send({ type: 'archive', ...on }, `Archived ${piece.title}`))}
      {offers.restore && item('Restore from the archive', () => send({ type: 'restore', ...on }, `Restored ${piece.title}`))}
      {offers.remove && (
        <Removal asking={asking === 'remove'} ask={() => setAsking('remove')} keep={() => setAsking(null)}
          remove={() => send({ type: 'remove', ...on }, `Removed ${piece.title}`)} />
      )}
      {offers.earlier !== null && item('Move earlier', () => send({ type: 'move', ...on, placement: { order: offers.earlier! } }, `Moved ${piece.title} earlier`))}
      {offers.targets.length > 0 && (
        <button class="btn sm ghost" type="button" aria-expanded={asking === 'link'} onClick={() => setAsking(asking === 'link' ? null : 'link')}>Link to…</button>
      )}
      {asking === 'link' && <Links piece={piece} offers={offers} send={send} />}
      {offers.download && <a class="btn sm ghost" href={offers.download.url} download={offers.download.name} onClick={shut}>Download</a>}
      <About piece={piece} shut={shut} />
    </div>
  );
}

export function PieceMenu({ piece, edit }: { piece: BenchPiece; edit: (() => void) | null }) {
  const menu = useRef<HTMLDetailsElement>(null);
  const [shown, setShown] = useState(false);
  const shut = () => { if (menu.current) menu.current.open = false; };
  useEffect(() => {
    const away = (e: Event) => menu.current?.open && !(e.target instanceof Node && menu.current.contains(e.target)) && shut();
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && menu.current?.open && (shut(), menu.current.querySelector('summary')?.focus());
    document.addEventListener('pointerdown', away);
    document.addEventListener('keydown', esc);
    return () => {
      document.removeEventListener('pointerdown', away);
      document.removeEventListener('keydown', esc);
    };
  }, []);
  const at = open.value;
  const offers = at && offersFor(piece, at, edit !== null);
  return (
    <details class="chat-menu piece-menu" ref={menu} onToggle={(e) => setShown(e.currentTarget.open)}>
      <summary class="btn sm ghost" aria-label="More for this result" title="More for this result">⋯</summary>
      {shown && at && offers && <Items at={at} piece={piece} edit={edit} offers={offers} shut={shut} />}
    </details>
  );
}
