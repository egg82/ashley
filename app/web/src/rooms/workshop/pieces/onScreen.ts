// What a live piece's card shares so it reads only while it can be seen: whether it is on screen, and a wait that ends
// early when it no longer is.
import type { RefObject } from 'preact';
import { useEffect, useState } from 'preact/hooks';

export const wait = (ms: number, signal: AbortSignal) => new Promise<void>((done) => {
  const timer = setTimeout(done, ms);
  signal.addEventListener('abort', () => { clearTimeout(timer); done(); }, { once: true });
});

/** Whether `box` is on screen now, on a page that is visible. */
export function useOnScreen(box: RefObject<HTMLElement>): boolean {
  const [inView, setInView] = useState(false);
  const [visible, setVisible] = useState(() => document.visibilityState === 'visible');
  useEffect(() => {
    const watch = new IntersectionObserver((entries) => setInView(entries[entries.length - 1]!.isIntersecting));
    watch.observe(box.current!);
    const moved = () => setVisible(document.visibilityState === 'visible');
    document.addEventListener('visibilitychange', moved);
    return () => { watch.disconnect(); document.removeEventListener('visibilitychange', moved); };
  }, []);
  return inView && visible;
}
