// The earlier shell's paths, which the backend's OAuth returns (`?link=`, `?connect=`) and her own words still link, go to
// where they live now, with their query and anchor kept.
import { MOVED } from '../rooms.ts';

/** Where `path` has moved to, with `search` and `hash` carried over; null when it has not moved. */
export function redirectFor(path: string, search: string, hash: string): string | null {
  const to = MOVED[path.length > 1 ? path.replace(/\/+$/, '') : path];
  return to === undefined ? null : `${to}${search}${hash}`;
}
