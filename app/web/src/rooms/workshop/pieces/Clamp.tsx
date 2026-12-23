import type { ComponentChildren } from 'preact';
import { useLayoutEffect, useRef, useState } from 'preact/hooks';

/** The tallest a body shows before it is cut with a fade and a "Show all". */
const CLAMP_PX = 360;

/** A body cut at its card's bottom edge (at least `CLAMP_PX`) when it is taller, with a fade and "Show all", which grows
 * the card to all of it. The fade and the button show only while the body overflows what the card shows. */
export function Clamp({ text, children }: { text: string; children: ComponentChildren }) {
  const box = useRef<HTMLDivElement>(null);
  const [tall, setTall] = useState(false);
  const [over, setOver] = useState(false);
  const [open, setOpen] = useState(false);
  useLayoutEffect(() => {
    const el = box.current;
    const body = el?.firstElementChild as HTMLElement | null;
    if (!el || !body) return;
    const measure = () => {
      setTall(body.scrollHeight > CLAMP_PX + 24);
      if (!open) setOver(body.scrollHeight > body.clientHeight + 1);
    };
    measure();
    const watch = new ResizeObserver(measure);
    watch.observe(el);
    watch.observe(body);
    return () => watch.disconnect();
  }, [text, open, tall]);
  const cls = `clamp${tall && !open ? ' cut' : ''}${over ? ' over' : ''}${open ? ' open' : ''}`;
  return (
    <div class={cls} ref={box} style={{ '--clamp': `${CLAMP_PX}px` }}>
      {children}
      {tall && (over || open) && (
        <button class="btn sm clamp-more" type="button" aria-expanded={open} onClick={() => setOpen(!open)}>
          {open ? 'Show less' : 'Show all'}
        </button>
      )}
    </div>
  );
}
