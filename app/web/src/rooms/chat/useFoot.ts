// The chat's scroll stays with its reader as what it shows changes size: a line, a picture that loads late, older
// conversations read in above. At the foot they are kept at the foot; scrolled up, the line they are on stays put (the
// browser's own scroll anchoring does not on every width, and not in every browser). A message being sent brings them
// back to the foot, and so does entering another chat.
import { useEffect, useLayoutEffect, useRef } from 'preact/hooks';

const atEnd = (el: HTMLElement) => el.scrollHeight - el.scrollTop - el.clientHeight < 8;
const below = (at: Element, el: Element) => at.getBoundingClientRect().top - el.getBoundingClientRect().top;

/** The first line or result that starts in view, or failing that the last one, and how far down the view it is. */
function placeIn(el: HTMLElement) {
  const all = Array.from(el.querySelectorAll('.chat-talk > *, .chat-results > *'));
  const at = all.find((one) => below(one, el) >= -1) ?? all.at(-1);
  return at ? { at, down: below(at, el) } : null;
}

export function useFoot(chat: number | null, sending: boolean) {
  const scroll = useRef<HTMLDivElement>(null);
  const column = useRef<HTMLDivElement>(null);
  const foot = useRef(true);
  const last = useRef(0);
  const place = useRef<ReturnType<typeof placeIn>>(null);
  /** Takes where the view is now as where the reader is. */
  const mark = (el: HTMLElement) => {
    last.current = el.scrollTop;
    place.current = foot.current ? null : placeIn(el);
  };
  const keep = () => {
    const el = scroll.current;
    if (!el) return;
    const was = place.current;
    if (foot.current) el.scrollTop = el.scrollHeight;
    // A position that has changed unheard is a scroll under way or the browser's own anchoring, which is left to it.
    else if (was?.at.isConnected && el.scrollTop === last.current) {
      const moved = below(was.at, el) - was.down;
      if (Math.abs(moved) >= 1) el.scrollTop += moved;
    }
    mark(el);
  };
  const toFoot = () => {
    foot.current = true;
    keep();
  };
  useLayoutEffect(toFoot, [chat]);
  useLayoutEffect(() => { if (sending) toFoot(); }, [sending]);
  useEffect(() => {
    const el = scroll.current;
    if (!el || !column.current) return;
    const watch = new ResizeObserver(keep);
    watch.observe(el);
    watch.observe(column.current);
    return () => watch.disconnect();
  }, []);
  // A scroll that is heard with nothing moved is our own, and what has grown since is still to be allowed for. Only a
  // move upwards leaves the foot.
  const onScroll = () => {
    const el = scroll.current;
    if (!el || el.scrollTop === last.current) return;
    if (atEnd(el)) foot.current = true;
    else if (el.scrollTop < last.current) foot.current = false;
    mark(el);
  };
  // Opening something (Show all, a menu, what a run said) leaves the reader on what they opened.
  const onClick = (e: Event) => {
    if (!(e.target instanceof Element) || !e.target.closest('summary, [aria-expanded]')) return;
    foot.current = false;
    place.current = null;
  };
  /** Brings the element with `id` into the middle of the view and leaves the reader there. */
  const show = (id: string) => {
    const el = scroll.current;
    const at = document.getElementById(id);
    if (!el || !at) return;
    at.scrollIntoView({ block: 'center' });
    foot.current = atEnd(el);
    mark(el);
  };
  return { scroll, column, onScroll, onClick, show };
}
