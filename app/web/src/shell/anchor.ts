// A link into a room by anchor (`/devices#push`, the menu's You rows): once the room has the element, scroll it into view.
// A room may fill its panels after arriving, so the page is watched briefly for the element.
import { reduced } from './motion';

const WAIT_MS = 4000;

/** The element id a location hash names, or null for no hash. */
export function anchorId(hash: string): string | null {
  if (hash.length < 2) return null;
  try {
    return decodeURIComponent(hash.slice(1));
  } catch {
    return null;
  }
}

/** Scroll to the element the current hash names, now or when it appears; the returned function stops waiting. */
export function scrollToAnchor(): () => void {
  const id = anchorId(location.hash);
  if (id === null) return () => {};
  const go = (): boolean => {
    const el = document.getElementById(id);
    el?.scrollIntoView({ behavior: reduced() ? 'auto' : 'smooth', block: 'start' });
    return el !== null;
  };
  if (go()) return () => {};
  const watch = new MutationObserver(() => go() && watch.disconnect());
  watch.observe(document.body, { childList: true, subtree: true });
  const giveUp = setTimeout(() => watch.disconnect(), WAIT_MS);
  return () => {
    clearTimeout(giveUp);
    watch.disconnect();
  };
}
