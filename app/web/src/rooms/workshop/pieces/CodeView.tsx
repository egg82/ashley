// A code piece: its source in a block, cut at the card's bottom edge as other long bodies are. While she has lines of it
// highlighted (`piece.line_pointer`) the block wraps and scrolls in its own box, as a reader's text does, and the lines
// are brought into view in that box, once for each new highlight and once when the piece first shows after a reload.
import { useEffect, useRef } from 'preact/hooks';
import type { BenchPiece } from '../../../api/types';
import { CodeBlock } from '../../../highlight/CodeBlock';
import type { Language } from '../../../highlight/languages';
import { apply } from '../model/bench';
import { lineWords, type LinesPointer } from '../model/lines';
import { Clamp } from './Clamp';
import { bringIntoView } from './intoView';
import { Foot } from './Status';

function Pointed({ piece, language, point, closed }: { piece: BenchPiece; language: Language | null; point: LinesPointer; closed: boolean }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const frame = requestAnimationFrame(() => {
      const mark = box.current?.querySelector<HTMLElement>('.code-mark');
      if (box.current && mark) bringIntoView(box.current, mark);
    });
    return () => cancelAnimationFrame(frame);
  }, [point.seq]);
  return (
    <div class="pbody code pointed">
      <div class="code-text" ref={box} tabIndex={0} role="region" aria-label={`Source of ${piece.title}`}>
        <CodeBlock code={piece.body} language={language} mark={point} />
      </div>
      <Foot say={<span class="meta">She points at {lineWords(point)}</span>}>
        {!closed && (
          <button class="btn sm ghost" type="button"
            onClick={() => void apply({ type: 'clear_point', piece_id: piece.id, base_version: piece.piece_version })}>
            Clear highlight
          </button>
        )}
      </Foot>
    </div>
  );
}

export function CodeView({ piece, language, closed }: { piece: BenchPiece; language: Language | null; closed: boolean }) {
  const point = piece.line_pointer;
  if (point) return <Pointed piece={piece} language={language} point={point} closed={closed} />;
  return (
    <Clamp text={piece.body}>
      <div class="pbody code"><CodeBlock code={piece.body} language={language} /></div>
    </Clamp>
  );
}
