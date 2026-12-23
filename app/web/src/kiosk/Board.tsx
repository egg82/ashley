// A laid-out screen: the pieces she arranged on a four-column grid by size, each drawn by its kind, animated by piece id
// when the arrangement changes (`rooms/workshop/pieces/flip.ts`). Under reduced motion a change just lands. A pinned piece
// says so, and in Arrange each has its handle (`ArrangeParts.tsx`).
import { useLayoutEffect, useRef } from 'preact/hooks';
import { animateLayout, elements, measure, type Box } from '../rooms/workshop/pieces/flip';
import { drawPart, type PartSources } from '../components/parts/registry';
import { reduced } from '../shell/motion';
import { Handle, pinnedWords } from './ArrangeParts';
import { arranging } from './arrange';
import { follow, lifted } from './drag';
import type { Layout } from './layout';
import { NARROW, rowsOf, WIDE } from './rows';
import { kioskAgenda, kioskAttention, kioskControls, kioskHome, kioskPrinter, kioskWeather } from './sources';
import { Talk } from './Talk';

const SOURCES: PartSources = {
  controls: kioskControls, home: kioskHome, attention: kioskAttention, printer: kioskPrinter, agenda: kioskAgenda, weather: kioskWeather, conversation: () => <Talk />,
};

function signature(layout: Layout): string {
  return layout.placed.map((p) => `${p.id}:${p.kind}:${p.size}`).join(',');
}

function useLayoutMotion(grid: { current: HTMLDivElement | null }, layout: Layout): void {
  const last = useRef<{ boxes: Map<number, Box>; els: Map<number, HTMLElement>; sig: string } | null>(null);
  useLayoutEffect(() => {
    const g = grid.current;
    if (!g) return;
    const sig = signature(layout);
    if (last.current && last.current.sig !== sig && !reduced()) animateLayout(g, last.current, lifted.value);
    last.current = { boxes: measure(g), els: elements(g), sig };
    follow();
  });
}

export function Board({ layout }: { layout: Layout }) {
  const grid = useRef<HTMLDivElement>(null);
  useLayoutMotion(grid, layout);
  const on = arranging.value && layout.arrange_idle_s !== null;
  return (
    <div class={`k-board${on ? ' arranging' : ''}`} ref={grid} style={{ '--rows-wide': rowsOf(layout.placed, WIDE), '--rows-narrow': rowsOf(layout.placed, NARROW) }}>
      {layout.placed.map((p) => (
        <div key={p.id} class={`k-p k-${p.kind}`} data-piece={p.id} data-size={p.size} data-kind={p.kind}>
          {drawPart(p.kind, SOURCES)}
          {p.pinned && <span class="k-pin-tag">{pinnedWords(p)}</span>}
          {on && <Handle piece={p} />}
        </div>
      ))}
    </div>
  );
}
