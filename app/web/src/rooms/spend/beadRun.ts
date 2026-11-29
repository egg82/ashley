// The flow picture's frame loop: runs only while shown, and draws no more often than `gap` ms. The timestamps are the
// browser's own, so a resume lands where the beads would have been.
export function beadRun(
  frame: (ms: number) => void,
  raf: (cb: (ms: number) => void) => number,
  caf: (id: number) => void,
  gap = 30,
): { show: (on: boolean) => void } {
  let id = 0;
  let last = -Infinity;
  const tick = (ms: number) => {
    if (ms - last >= gap) {
      last = ms;
      frame(ms);
    }
    id = raf(tick);
  };
  return {
    show(on) {
      if (on && !id) id = raf(tick);
      if (!on && id) {
        caf(id);
        id = 0;
      }
    },
  };
}
