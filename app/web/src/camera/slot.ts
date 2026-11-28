// Where the camera card draws: the first `[data-interrupt]` spot a room lays out, else (null) today's fixed corner.
// The same chain as `shell/her/dock.ts`, which finds her dock; a room added later gets the corner until it lays one out.
import { useEffect, useState } from 'preact/hooks';

export const SLOT = '[data-interrupt]';

export interface Scope {
  querySelector(selector: string): Element | null;
}

export function findSlot(scope: Scope): Element | null {
  return scope.querySelector(SLOT);
}

/** Calls `moved` with the slot now in force whenever it changes; returns the stop function. */
export function watchSlot(
  doc: Scope & { body: Node },
  observe: (onMutate: () => void) => { observe(n: Node, o: MutationObserverInit): void; disconnect(): void },
  moved: (slot: Element | null) => void,
): () => void {
  let held = findSlot(doc);
  const mo = observe(() => {
    const now = findSlot(doc);
    if (now === held) return;
    held = now;
    moved(now);
  });
  mo.observe(doc.body, { childList: true, subtree: true });
  return () => mo.disconnect();
}

export function useInterruptSlot(): Element | null {
  const [slot, setSlot] = useState<Element | null>(() => findSlot(document));
  useEffect(() => {
    setSlot(findSlot(document));
    return watchSlot(document, (f) => new MutationObserver(f), setSlot);
  }, []);
  return slot;
}
