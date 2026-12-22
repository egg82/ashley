// Whether a media query matches, kept current as the screen changes.
import { useEffect, useState } from 'preact/hooks';

/** Phone width, the design's: at or below it the tab bar replaces the sidebar and the Desk's columns give way to one. */
export const PHONE = '(max-width: 740px)';

export function useMedia(query: string): boolean {
  const [matches, setMatches] = useState(() => matchMedia(query).matches);
  useEffect(() => {
    const list = matchMedia(query);
    const on = () => setMatches(list.matches);
    on();
    list.addEventListener('change', on);
    return () => list.removeEventListener('change', on);
  }, [query]);
  return matches;
}
