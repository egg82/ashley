// Home at phone width: a list, voice and quick capture first. The greeting, a big hold-to-talk, the composer for a line or
// a link, attach, her thread kept short, then what waits on the person and what she is doing. Find and the house are
// the tab bar's. A
// bench on that list opens its pieces, and a piece opens on its own (`OnePiece.tsx`) over the list, which Back brings back;
// an errand's row opens its card over the list the same way.
import { useEffect, useRef, useState } from 'preact/hooks';
import type { ComponentChildren } from 'preact';
import type { WorkItem } from '../../../api/types';
import { drawPart } from '../../../components/parts/registry';
import { PERSON_SOURCES } from '../../../session/parts';
import { TalkButton, TalkLine } from '../../../speech/TalkButton';
import { Board } from '../board/Board';
import { SHORT_LANES } from '../board/lanes';
import { Composer } from '../Composer';
import { Attach } from './Attach';
import { BenchPieces } from './BenchPieces';
import { OnePiece } from './OnePiece';
import { useDrops } from './useDrops';

type ComposerProps = Parameters<typeof Composer>[0];

export function Pocket({ open, head, thread, composer }: { open: number | null; head: ComponentChildren; thread: ComponentChildren; composer: ComposerProps }) {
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
      {one && <OnePiece bench={one.bench} piece={one.piece} open={(piece) => setOne({ bench: one.bench, piece })} back={() => setOne(null)} />}
      {card && (
        <div class="one-card">
          <button class="btn one-back" type="button" onClick={() => setCard(null)}><span aria-hidden="true">{'←'}</span> Back to the list</button>
          {drawPart(card.part, PERSON_SOURCES, card.ref)}
        </div>
      )}
      <div class="pocket-list" hidden={one !== null || card !== null}>
        {head}
        <div class="pocket-talk">
          <TalkButton talk={composer.talking} disabled={composer.disabled} onHeld={setHeld} />
          <TalkLine talk={composer.talking} held={held} />
        </div>
        <Composer {...composer} voice={false} />
        <Attach disabled={composer.disabled} from={composer.thread} onFiles={(files) => void drops.files(files)} />
        <div class="pocket-thread">{thread}</div>
        <section class="pocket-board" aria-label="Board">
          <Board open={open} only={full ? undefined : [...SHORT_LANES, 'would_like']} extra={extra} openPart={(part, ref) => setCard({ part, ref })} />
          <button class="btn pocket-more" type="button" aria-expanded={full} onClick={() => setFull(!full)}>
            {full ? 'Short list' : 'Full board'}
          </button>
        </section>
      </div>
    </div>
  );
}
