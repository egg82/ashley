import type { RefObject } from 'preact';
import { useEffect, useState } from 'preact/hooks';

/** Whether `box` has been in view; `again` forgets that, so the next time it is in view counts anew. */
export function useSeen(box: RefObject<HTMLElement>): { seen: boolean; again: () => void } {
  const [seen, setSeen] = useState(false);
  useEffect(() => {
    const el = box.current;
    if (!el || seen) return;
    const watch = new IntersectionObserver((entries) => {
      if (entries.some((e) => e.isIntersecting)) setSeen(true);
    });
    watch.observe(el);
    return () => watch.disconnect();
  }, [seen]);
  return { seen, again: () => setSeen(false) };
}
