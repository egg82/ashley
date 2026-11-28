// One bench, at `/workshop/<id>`: its bar, a line for a change that didn't go through, and the floor: its pieces drawn as
// a mindmap (`canvas/BenchCanvas.tsx`) that takes dropped files, their shelf, and the talk over the canvas's foot
// (`BenchTalk.tsx`). Opened from the benches, the plate grows out of the card that was picked (`plate.ts`).
import { useEffect, useLayoutEffect, useRef, useState } from 'preact/hooks';
import { benchState, detail, enterBench, leaveBench, loadBench, notice } from '../model/bench';
import { loadRules, rules } from '../model/benches';
import { enterTalk, leaveTalk } from '../model/talk';
import { clearMarks } from '../pieces/marks';
import { BenchCanvas } from '../canvas/BenchCanvas';
import { INTERRUPT } from '../canvas/inset';
import { useOccupied } from '../canvas/useOccupied';
import type { Locate } from '../canvas/drop';
import { DropFiles } from './Upload';
import { whyNot } from '../pieces/why';
import { Away } from './Away';
import { BenchBar } from './BenchBar';
import { BenchTalk } from './BenchTalk';
import { growFromCard } from './plate';
import { Shelf } from './Shelf';
import { StageLog } from './StageLog';

function Down() {
  const state = benchState.value;
  if (state === 'loading') return <p class="chat-quiet meta">Reading…</p>;
  if (state === 'missing') {
    return (
      <div class="panel mem-down ws-down">
        <div class="mem-down-says"><b>No bench of yours here.</b><a class="btn" href="/workshop">Your benches</a></div>
      </div>
    );
  }
  return (
    <div class="panel mem-down ws-down" role="alert">
      <div class="mem-down-says">
        <b>{state === 'unreachable' ? "Can't reach Ashley right now." : "This bench didn't load."}</b>
        <button class="btn" type="button" onClick={() => void loadBench()}>Try again</button>
      </div>
    </div>
  );
}

function useBench(id: number): void {
  useEffect(() => {
    enterBench(id);
    void loadRules();
    return () => {
      leaveBench();
      leaveTalk();
      clearMarks();
    };
  }, [id]);
  const thread = detail.value?.bench.id === id ? detail.value.bench.thread : null;
  useEffect(() => {
    if (thread) enterTalk(id, thread);
  }, [id, thread]);
}

export function BenchView({ id }: { id: number }) {
  useBench(id);
  const [adding, setAdding] = useState(false);
  const locate = useRef<Locate | null>(null);
  const plate = useRef<HTMLDivElement>(null);
  const [slot, setSlot] = useState<HTMLElement | null>(null);
  const interrupt = useOccupied(slot);
  useLayoutEffect(() => growFromCard(plate.current, id), [id]);
  const bench = detail.value?.bench.id === id ? detail.value : null;
  const said = notice.value;
  return (
    <div class="bench wb" ref={plate}>
      {!bench || benchState.value === 'missing' ? <Down /> : (
        <>
          <BenchBar bench={bench} rules={rules.value} add={() => setAdding(true)} />
          {said && !said.ok && said.why !== 'stale_base' && <p class="ws-notice" role="status">{whyNot(said.why)}</p>}
          <div class="floor">
            <DropFiles bench={id} enabled={bench.bench.closed_at === null} locate={locate}>
              <BenchCanvas bench={bench} rules={rules.value} adding={adding} doneAdding={() => setAdding(false)} locate={locate} interrupt={interrupt} />
              <Shelf bench={bench} rules={rules.value} />
            </DropFiles>
            <BenchTalk bench={bench} />
            <StageLog bench={bench} />
            <Away bench={bench} />
            <div class="wb-interrupt" data-interrupt ref={setSlot}
              style={{ right: `${INTERRUPT.right}px`, bottom: `${INTERRUPT.bottom}px`, width: `min(${INTERRUPT.w}px, calc(100% - ${2 * INTERRUPT.right}px))` }} />
          </div>
        </>
      )}
    </div>
  );
}
