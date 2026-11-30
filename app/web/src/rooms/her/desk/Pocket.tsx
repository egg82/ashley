// Her room at phone width: a list, voice and quick capture first. A big hold-to-talk, the composer for a line or a link,
// attach, Find, her thread kept short, then what waits on the person and what she is doing, and the house's controls. A
// bench on that list opens its pieces, and a piece opens on its own (`OnePiece.tsx`) over the list, which Back brings back;
// an errand's row opens its card over the list the same way.
import { useEffect, useRef, useState } from 'preact/hooks';
import type { ComponentChildren } from 'preact';
import type { WorkItem } from '../../../api/types';
import { drawPart } from '../../../components/parts/registry';
import { PERSON_SOURCES } from '../../../session/parts';
import { TalkButton, TalkLine } from '../../../speech/TalkButton';
import { Board } from '../board/Board';
import { Composer } from '../Composer';
import { Attach } from './Attach';
import { BenchPieces } from './BenchPieces';
import { OnePiece } from './OnePiece';
import { useDrops } from './useDrops';

/** The lanes the short list shows; the rest are one tap away on the full board. */
const SHORT = ['waiting', 'doing'] as const;

type ComposerProps = Parameters<typeof Composer>[0];

export function Pocket({ open, thread, composer }: { open: number | null; thread: ComponentChildren; composer: ComposerProps }) {
  const [held, setHeld] = useState(false);
  const [full, setFull] = useState(false);
  const [one, setOne] = useState<{ bench: number; piece: number } | null>(null);
  const [card, setCard] = useState<{ part: string; ref: string } | null>(null);
  const pocket = useRef<HTMLDivElement>(null);
  useEffect(() => { if (pocket.current) pocket.current.scrollTop = 0; }, [one, card]);
  const extra = (item: WorkItem) => (item.kind === 'bench'
    ? <BenchPieces bench={item.id} look={(piece) => setOne({ bench: item.id, piece })} /> : null);
  const drops = useDrops(composer.thread, composer.send);
  return (
    <div class={`pocket${drops.over ? ' dropping' : ''}`} ref={pocket} {...drops.handlers}>
      {one && <OnePiece bench={one.bench} piece={one.piece} back={() => setOne(null)} />}
      {card && (
        <div class="one-card">
          <button class="btn one-back" type="button" onClick={() => setCard(null)}><span aria-hidden="true">{'←'}</span> Back to the list</button>
          {drawPart(card.part, PERSON_SOURCES, card.ref)}
        </div>
      )}
      <div class="pocket-list" hidden={one !== null || card !== null}>
        <div class="pocket-talk">
          <TalkButton talk={composer.talking} disabled={composer.disabled} onHeld={setHeld} />
          <TalkLine talk={composer.talking} held={held} />
        </div>
        <Composer {...composer} voice={false} />
        <Attach disabled={composer.disabled} onFiles={(files) => void drops.files(files)} />
        <div class="pocket-find" id="pocket-find">{drawPart('find', PERSON_SOURCES)}</div>
        <div class="pocket-thread">{thread}</div>
        <section class="pocket-board" aria-label="Board">
          <Board open={open} only={full ? undefined : SHORT} extra={extra} openPart={(part, ref) => setCard({ part, ref })} />
          <button class="btn pocket-more" type="button" aria-expanded={full} onClick={() => setFull(!full)}>
            {full ? 'Short list' : 'Full board'}
          </button>
        </section>
        <section class="house pocket-house" id="pocket-house" aria-label="House">{drawPart('controls', PERSON_SOURCES)}</section>
      </div>
    </div>
  );
}
