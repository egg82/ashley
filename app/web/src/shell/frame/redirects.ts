// Earlier paths, which the backend's OAuth returns (`?link=`, `?connect=`) and her own words still link, go to
// where they live now, with their query and anchor kept.
import { movedTo } from '../rooms.ts';

/** Where `path` has moved to, with `search` and `hash` carried over; null when it has not moved. */
export function redirectFor(path: string, search: string, hash: string): string | null {
  const to = movedTo(path);
  return to === null ? null : `${to}${search}${hash}`;
}
