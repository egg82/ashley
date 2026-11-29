// Whether `el` holds a child: the slot is open while a card has been portalled into it (`camera/slot.ts`).
import { useEffect, useState } from 'preact/hooks';

export function useOccupied(el: Element | null): boolean {
  const [on, setOn] = useState(false);
  useEffect(() => {
    if (!el) return;
    const read = () => setOn(el.childElementCount > 0);
    read();
    const watch = new MutationObserver(read);
    watch.observe(el, { childList: true });
    return () => watch.disconnect();
  }, [el]);
  return on;
}

/** `el`'s width in px, 0 until it is laid out. */
export function useWidth(el: Element | null): number {
  const [w, setW] = useState(0);
  useEffect(() => {
    if (!el) return;
    const read = () => setW(el.clientWidth);
    read();
    const watch = new ResizeObserver(read);
    watch.observe(el);
    return () => watch.disconnect();
  }, [el]);
  return w;
}
